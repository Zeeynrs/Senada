"""Daily Mixes on Home: a few mixes made each day from the songs the user plays most.

Ported from Senada Mobile (senada/catalog/dailymix). The artists heard most (recent plays
count double and more for songs played again, liked songs once) are the anchors of the mixes.
Each mix starts from one song of its anchor, asks YouTube Music for that song's radio, and
blends songs the user already knows (by the anchor or by artists the radio brought up) with
new songs from the radio: about a third familiar, never three familiar songs in a row, and no
more than a third by the anchor itself. The next anchor is an artist whose songs the earlier
radios did not already cover, so the mixes sound different from each other. No song is in
two mixes.

The mixes are made once per local day and kept in the cache folder (daily_mixes.json) until
the next day. The radios cost a few requests, so the calls made each day are counted (before
each request, so a crash still counts it); a call that fails because the network is down is
given back and the whole day's mix is tried again the next time Home loads, while a refusal
for asking too often (HTTP 429) keeps its count. Radios that did arrive are kept for that
retry, so it does not ask for them again. Until today's mixes are ready, yesterday's stay.
"""

import datetime
import logging
import random
import threading
import time
import urllib.error
from dataclasses import dataclass, field
from itertools import zip_longest

from PySide6.QtCore import Property, QCoreApplication, QObject, QTimer, Signal, Slot

from . import matching, ytmusic
from .config import CACHE_DIR, read_json, write_private
from .i18n import tr

logger = logging.getLogger("senada.dailymix")

DAILY_MIX_FILE = CACHE_DIR / "daily_mixes.json"
MAX_MIXES = 6
TRACK_LIMIT = 50           # songs in a mix at most
MIN_TRACKS = 20            # a mix with fewer songs than this is left out
MIN_FAMILIAR = 8           # songs heard (or liked) before the first mix is made
FAMILIAR_PER_MIX = 10      # one more mix, up to MAX_MIXES, for every this many songs known
MIN_ANCHOR_SCORE = 4       # an artist needs about two plays to anchor a mix
MAX_PLAY_MULTIPLIER = 5
RADIO_CALLS_PER_DAY = 2 * MAX_MIXES
PLAY_WINDOW = 30 * 24 * 3600  # play counts of the last 30 days
LIBRARY_WINDOW = 150          # songs read from the history, liked songs and play counts
SHOWN_ARTISTS = 3
COVER_TILES = 4
TRACK_KEYS = ("uri", "id", "name", "artists", "artistId", "album", "albumId",
              "imageSmall", "image", "imageLarge", "durationMs", "explicit")


@dataclass
class Listening:
    """What the mixes grow from: the history (newest first), liked songs, and recent play
    counts as (song, plays)."""
    history: list = field(default_factory=list)
    liked: list = field(default_factory=list)
    plays: list = field(default_factory=list)

    def familiar(self) -> list[dict]:
        """Every YouTube Music song the user knows, once."""
        tracks = self.history + [t for t, _ in self.plays] + self.liked
        return unique_tracks(t for t in tracks if is_mix_track(t))


class BudgetSpent(Exception):
    """Today's radio calls are used up."""


def video_id(track: dict) -> str:
    uri = track.get("uri") or ""
    return uri.split(":", 2)[2] if uri.startswith("yt:track:") else ""


def is_mix_track(track: dict) -> bool:
    return bool(video_id(track))


def compact(track: dict) -> dict:
    return {k: track[k] for k in TRACK_KEYS if track.get(k) not in (None, "")}


def unique_tracks(tracks) -> list[dict]:
    seen, out = set(), []
    for t in tracks:
        uri = t.get("uri")
        if uri and uri not in seen:
            seen.add(uri)
            out.append(t)
    return out


def artist_names(track: dict) -> list[str]:
    """The song's artists, as YouTube Music lists them ("A, B"; "Tyler, The Creator" stays whole)."""
    return matching.artist_names(track.get("artists") or "")


def artist_key(name: str) -> str:
    return matching.normalize(name) or name.strip().lower()


def artist_keys(track: dict) -> set[str]:
    return {artist_key(a) for a in artist_names(track)}


def has_artist(track: dict, key: str) -> bool:
    return key in artist_keys(track)


def interleave(*lists) -> list:
    """One from each list in turn."""
    return [x for x in (y for row in zip_longest(*lists) for y in row) if x is not None]


def rank_artists(listening: Listening) -> list[str]:
    """The artists heard most, best first (their names as first seen). Only the first artist
    of a song counts; liked songs count once, plays twice, more for songs played again."""
    if not listening.history and not listening.plays:
        return []  # liked songs alone say too little about what is played
    counts = {t.get("uri"): n for t, n in listening.plays}
    scores, names, order = {}, {}, {}

    def add(track, weight):
        if not is_mix_track(track) or not artist_names(track):
            return
        name = artist_names(track)[0]
        key = artist_key(name)
        if key not in scores:
            scores[key], names[key], order[key] = 0, name, len(order)
        scores[key] += weight

    seen = set()
    for t in listening.history:
        seen.add(t.get("uri"))
        add(t, 2 * min(max(counts.get(t.get("uri"), 1), 1), MAX_PLAY_MULTIPLIER))
    for t, n in listening.plays:
        if t.get("uri") not in seen:
            add(t, 2 * min(max(n, 1), MAX_PLAY_MULTIPLIER))
    for t in listening.liked:
        add(t, 1)
    ranked = sorted(scores, key=lambda k: (-scores[k], order[k]))
    return [names[k] for k in ranked if scores[k] >= MIN_ANCHOR_SCORE]


def mix_count(listening: Listening) -> int:
    """How many mixes there is enough history for (0: no shelf)."""
    known = len(listening.familiar())
    if known < MIN_FAMILIAR:
        return 0
    return max(1, min(MAX_MIXES, known // FAMILIAR_PER_MIX))


class _AnchorPicker:
    """Picks each mix's artist and its first song, steering away from tastes the radios of the
    earlier mixes already cover."""

    def __init__(self, listening: Listening, day: datetime.date):
        self.day = day
        self.ranked = rank_artists(listening)
        self.songs_by_artist = {}
        for t in listening.familiar():
            for key in artist_keys(t):
                self.songs_by_artist.setdefault(key, []).append(t)

    def next(self, previous: list[tuple[dict, list]]):
        used_seeds = {a["seed"]["uri"] for a, _ in previous}
        used_artists = {artist_key(a["artist"]) for a, _ in previous}
        radio_artists = {}
        for t in unique_tracks(t for _, tracks in previous for t in tracks):
            for key in artist_keys(t):
                radio_artists[key] = radio_artists.get(key, 0) + 1
        candidates = []
        for artist in self.ranked:
            key = artist_key(artist)
            songs = [t for t in self.songs_by_artist.get(key, []) if t["uri"] not in used_seeds]
            if key in used_artists or not songs:
                continue
            independent = [t for t in songs if not any(has_artist(t, u) for u in used_artists)]
            candidates.append((artist, songs, independent, radio_artists.get(key, 0)))
        # one song of an artist may turn up in a radio by chance; more than that means the
        # earlier mixes already sound like this artist
        chosen = (next((c for c in candidates if c[2] and c[3] < 2), None)
                  or next((c for c in candidates if c[2]), None)
                  or (candidates[0] if candidates else None))
        if chosen is None:
            return None
        artist, songs, independent, _ = chosen
        seeds = independent or songs
        seed = seeds[(self.day.toordinal() + len(previous)) % len(seeds)]  # another song each day
        return {"artist": artist, "seed": seed}


def build_mixes(day: datetime.date, listening: Listening, radio, max_mixes: int | None = None) -> list[dict]:
    """The mixes for `day`; `radio(video_id)` gives YouTube Music's radio for a song. The same
    day and listening give the same mixes."""
    return _build(day, listening, radio, max_mixes)[0]


def _build(day, listening, radio, max_mixes=None) -> tuple[list[dict], int]:
    """(mixes, how many anchors were found)."""
    wanted = mix_count(listening) if max_mixes is None else min(max_mixes, mix_count(listening))
    picker = _AnchorPicker(listening, day)
    radios = []
    while len(radios) < wanted:
        anchor = picker.next(radios)
        if anchor is None:
            break
        tracks = [t for t in radio(video_id(anchor["seed"])) or [] if is_mix_track(t)]
        radios.append((anchor, tracks))
    return _compose(day, listening.familiar(), radios), len(radios)


def _share(radios: list[list[dict]]) -> list[tuple[list, list]]:
    """Each radio's songs no other radio has, and its share of the songs several have: each of
    those goes to the radio that has the fewest songs so far."""
    choices = [{t["uri"]: t for t in tracks} for tracks in radios]
    owners = {}
    for i, tracks in enumerate(choices):
        for uri in tracks:
            owners.setdefault(uri, []).append(i)
    exclusive = [[t for uri, t in tracks.items() if len(owners[uri]) == 1] for tracks in choices]
    shared = [[] for _ in radios]
    for uri, indexes in owners.items():
        if len(indexes) > 1:
            best = min(indexes, key=lambda i: len(exclusive[i]) + len(shared[i]))
            shared[best].append(choices[best][uri])
    return list(zip(exclusive, shared))


def _take_capped(tracks: list[dict], count: int, key: str, cap: int) -> list[dict]:
    """The first `count` songs, with at most `cap` of them by the artist `key`."""
    out, by_anchor = [], 0
    for t in tracks:
        if len(out) == count:
            break
        if has_artist(t, key):
            if by_anchor >= cap:
                continue
            by_anchor += 1
        out.append(t)
    return out


def _select(familiar: list[dict], discoveries: list[dict], key: str) -> list[dict]:
    """The biggest mix with 30–40% familiar songs where there are enough, and at most a third
    by the anchor; familiar songs come every third place."""
    most = min(TRACK_LIMIT, len(familiar) + len(discoveries))
    for total in range(most, 1, -1):
        cap = max(1, total // 3)
        max_familiar = min(len(familiar), max(1, total * 2 // 5))
        ideal = max(1, total // 3)
        for count in sorted(range(max(1, total - len(discoveries)), max_familiar + 1), key=lambda n: abs(n - ideal)):
            known = _take_capped(familiar, count, key, cap)
            if len(known) < count:
                continue
            new = _take_capped(discoveries, total - count, key, cap - sum(has_artist(t, key) for t in known))
            if len(known) + len(new) == total:
                return interleave(known, new[0::2], new[1::2])
    return []


def _mix_artists(anchor: str, tracks: list[dict]) -> list[str]:
    """The anchor and the artists heard most in the mix; a fourth name says there are more."""
    by_key = {}
    for t in tracks:
        for name in artist_names(t):
            by_key.setdefault(artist_key(name), []).append(name)
    others = sorted((names for key, names in by_key.items() if key != artist_key(anchor)), key=len, reverse=True)
    return [anchor] + [names[0] for names in others[:SHOWN_ARTISTS]]


def _covers(seed: dict, tracks: list[dict]) -> list[str]:
    """Covers for the collage: the seed's, then songs of other artists, one per artist."""
    out, artists = [], set()
    for t in [seed] + tracks:
        image = t.get("image") or t.get("imageLarge") or t.get("imageSmall")
        key = artist_names(t)[0].lower() if artist_names(t) else ""
        if image and key not in artists and image not in out:
            artists.add(key)
            out.append(image)
        if len(out) == COVER_TILES:
            break
    return out


def _compose(day: datetime.date, known: list[dict], radios: list[tuple[dict, list]]) -> list[dict]:
    known_uris = {t["uri"] for t in known}
    seed_uris = {a["seed"]["uri"] for a, _ in radios}
    anchor_keys = {artist_key(a["artist"]) for a, _ in radios}
    pools = _share([[t for t in tracks if t["uri"] not in known_uris] for _, tracks in radios])
    used, mixes = set(), []
    for (anchor, tracks), (exclusive, shared) in zip(radios, pools):
        key = artist_key(anchor["artist"])
        rng = random.Random(day.toordinal() * MAX_MIXES + len(mixes))
        related = {k for t in tracks for k in artist_keys(t) if k and k not in anchor_keys}
        familiar = [t for t in known if t["uri"] not in used and t["uri"] not in seed_uris
                    and (has_artist(t, key) or artist_keys(t) & related)]
        rng.shuffle(familiar)
        exclusive, shared = list(exclusive), list(shared)
        rng.shuffle(exclusive)
        rng.shuffle(shared)
        chosen = _select([anchor["seed"]] + familiar, exclusive + shared, key)
        if len(chosen) < MIN_TRACKS:
            continue
        used.update(t["uri"] for t in chosen)
        seed = anchor["seed"]
        mixes.append({
            "date": day.isoformat(),
            "number": len(mixes) + 1,
            "artists": _mix_artists(anchor["artist"], chosen),
            "covers": _covers(seed, chosen),
            "imageSmall": seed.get("imageSmall") or chosen[0].get("imageSmall", ""),
            "image": seed.get("image") or chosen[0].get("image", ""),
            "imageLarge": seed.get("imageLarge") or seed.get("image") or chosen[0].get("imageLarge", ""),
            "tracks": [compact(t) for t in chosen],
        })
    return mixes


# ---- kept on disk --------------------------------------------------------------------


def _valid(mixes) -> list[dict]:
    """The stored mixes if they make sense together, else none (they are made again)."""
    try:
        if not isinstance(mixes, list) or len(mixes) > MAX_MIXES:
            return []
        if [m["number"] for m in mixes] != list(range(1, len(mixes) + 1)):
            return []
        if len({m["date"] for m in mixes}) > 1:
            return []
        for m in mixes[:1]:
            datetime.date.fromisoformat(m["date"])
        uris = [t["uri"] for m in mixes for t in m["tracks"]]
        if len(uris) != len(set(uris)) or not all(u.startswith("yt:track:") for u in uris):
            return []
        if not all(m["artists"] and 2 <= len(m["tracks"]) <= TRACK_LIMIT for m in mixes):
            return []
    except (KeyError, TypeError, ValueError):
        return []
    return mixes


class DailyMixStore:
    """The mixes and the day's radio calls, in one JSON file."""

    def __init__(self, path=DAILY_MIX_FILE):
        self.path = path

    def load(self) -> dict:
        data = read_json(self.path)
        mixes = _valid(data.get("mixes"))
        radios = data.get("radios")
        calls = data.get("radioCalls")
        return {
            "date": mixes[0]["date"] if mixes else "",
            "mixes": mixes,
            "attemptDate": data.get("attemptDate") if isinstance(data.get("attemptDate"), str) else "",
            "radioCalls": min(max(calls, 0), RADIO_CALLS_PER_DAY) if isinstance(calls, int) else 0,
            "radios": radios if isinstance(radios, dict) else {},
        }

    def save(self, snapshot: dict):
        try:
            write_private(self.path, {k: snapshot[k] for k in ("mixes", "attemptDate", "radioCalls", "radios")})
        except OSError as e:
            logger.warning("the daily mixes were not saved: %s", e)


def rate_limited(error: Exception) -> bool:
    cause = error.__cause__
    return isinstance(cause, urllib.error.HTTPError) and cause.code == 429


class DailyMixRepository:
    """Gives today's mixes: from the file when they were made today, else made now."""

    def __init__(self, store: DailyMixStore, listening, radio=ytmusic.up_next, on_building=None):
        self.store = store
        self.listening = listening      # () -> Listening
        self.radio = radio              # video id -> songs
        self.on_building = on_building  # called before the first request of a build
        self._lock = threading.Lock()

    def cached(self) -> list[dict]:
        return self.store.load()["mixes"]

    def refresh(self, today: datetime.date) -> list[dict]:
        with self._lock:
            snap = self.store.load()
            previous = snap["mixes"]
            if snap["date"] == today.isoformat():
                return previous
            if snap["attemptDate"] != today.isoformat():
                snap.update(attemptDate=today.isoformat(), radioCalls=0, radios={})
            told = False

            def radio(vid):
                nonlocal told
                if vid in snap["radios"]:
                    return snap["radios"][vid]
                if snap["radioCalls"] >= RADIO_CALLS_PER_DAY:
                    raise BudgetSpent()
                if not told and self.on_building is not None:
                    told = True
                    self.on_building()
                # counted before the request, so a request cut short still counts
                snap["radioCalls"] += 1
                self.store.save(snap)
                try:
                    tracks = [compact(t) for t in self.radio(vid) or []]
                except ytmusic.YTMusicError as e:
                    if not rate_limited(e):  # the network was down: this call is given back
                        snap["radioCalls"] -= 1
                        self.store.save(snap)
                    raise
                snap["radios"][vid] = tracks
                self.store.save(snap)
                return tracks

            try:
                mixes, anchors = _build(today, self.listening(), radio)
            except (ytmusic.YTMusicError, BudgetSpent) as e:
                logger.info("the daily mixes wait for the next try: %s", e or "no radio calls left today")
                return previous
            if mixes:
                snap.update(mixes=mixes, radios={})
                self.store.save(snap)
                return mixes
            if not anchors:  # too little history now: no shelf
                snap.update(mixes=[], radios={})
                self.store.save(snap)
                return []
            return previous


def load_listening(store, log=None) -> Listening:
    """The history, liked songs and play counts the mixes are made from."""
    plays = []
    if log is not None:
        try:
            plays = log.track_plays(time.time() - PLAY_WINDOW, LIBRARY_WINDOW)
        except Exception as e:  # noqa: BLE001 (the counts only refine the order)
            logger.warning("play counts were not read: %s", e)
    return Listening(store.history(LIBRARY_WINDOW), store.liked()[:LIBRARY_WINDOW], plays)


# ---- for QML ---------------------------------------------------------------------------


def mix_id(mix: dict) -> str:
    return f"{mix['date']}-{mix['number']}"


def subtitle(mix: dict) -> str:
    names = ", ".join(mix["artists"][:SHOWN_ARTISTS])
    return tr("{names} and more", names=names) if len(mix["artists"]) > SHOWN_ARTISTS else names


def card(mix: dict) -> dict:
    """A Home shelf card for a mix (its songs stay in Python)."""
    cid = mix_id(mix)
    return {"kind": "dailymix", "id": cid, "uri": f"senada:dailymix:{cid}", "number": mix["number"],
            "name": tr("Daily Mix {n}", n=mix["number"]), "subtitle": subtitle(mix), "covers": mix["covers"],
            "imageSmall": mix["imageSmall"], "image": mix["image"], "imageLarge": mix["imageLarge"],
            "count": len(mix["tracks"])}


class DailyMixes(QObject):
    """The Home shelf of Daily Mixes, and their pages (catalog kind "dailymix")."""
    changed = Signal()
    _building = Signal()

    def __init__(self, worker, store, log=None, repository: DailyMixRepository | None = None, parent=None):
        super().__init__(parent)
        self.worker = worker
        self._mixes = []
        self._loading = False
        self._busy = False
        self._fresh = 0  # bumps when a refresh delivers, so an older cache read is ignored
        self.repository = repository or DailyMixRepository(
            DailyMixStore(), lambda: load_listening(store, log), on_building=self._building.emit)
        self._building.connect(self._on_building)
        self._midnight = QTimer(self, singleShot=True, timeout=self._on_midnight)
        self._schedule_midnight()

    @Property("QVariantList", notify=changed)
    def mixes(self):
        return [card(m) for m in self._mixes]

    @Property(bool, notify=changed)
    def loading(self):
        """True while the first mixes are made and none are shown yet."""
        return self._loading and not self._mixes

    @Slot()
    def refresh(self):
        """Show the mixes kept on disk, and make today's if they are older (in the background)."""
        if self._busy:
            self.changed.emit()  # the language may have changed: names follow
            return
        self._busy = True
        seen = self._fresh
        if not self._mixes:
            self.worker.run(self.repository.cached, lambda mixes: self._show(mixes) if seen == self._fresh else None,
                            lambda e: None)
        self.worker.run(lambda: self.repository.refresh(datetime.date.today()), self._done, self._failed)

    def _on_building(self):
        self._loading = True
        self.changed.emit()

    def _show(self, mixes):
        self._mixes = list(mixes or [])
        self.changed.emit()

    def _done(self, mixes):
        self._fresh += 1
        self._busy = False
        self._loading = False
        self._show(mixes)

    def _failed(self, error):
        logger.warning("the daily mixes were not made: %s", error)
        self._busy = False
        self._loading = False
        self.changed.emit()

    def _schedule_midnight(self):
        if QCoreApplication.instance() is None:
            return
        now = datetime.datetime.now()
        tomorrow = datetime.datetime.combine(now.date() + datetime.timedelta(days=1), datetime.time())
        self._midnight.start(max(1, int((tomorrow.timestamp() - now.timestamp()) * 1000) + 50))

    def _on_midnight(self):
        self.refresh()
        self._schedule_midnight()

    def page(self, cid: str) -> dict:
        """A mix as a collection page (Catalog.load("dailymix", id)); runs on worker threads."""
        mix = next((m for m in list(self._mixes) if mix_id(m) == cid), None)
        if mix is None:
            raise LookupError(tr("This Daily Mix has made way for today's mixes. Open them on Home."))
        info = card(mix)
        return {**info, "typeLabel": tr("Made for you"), "date": mix["date"],
                "description": tr("Made today from the songs you play most, with songs like them. A new mix comes tomorrow."),
                "tracks": [dict(t) for t in mix["tracks"]], "playUri": info["uri"]}

    def close(self):
        self._midnight.stop()
