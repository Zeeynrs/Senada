"""Search by lyrics: "what's that song that goes …?" (Search → Lyrics).

The words typed are looked for in the lyrics Senada already has first: the lyrics saved with
offline songs, the .lrc files (or lyrics tags) of local files and the lyrics found for the songs
played this session. That needs no internet and stays on this computer. Then online:

  lrclib    LRCLIB's search. Its `q` only looks at the title, artist and album, not at the
            lyrics, but a remembered line is often the title; the records come with their lyrics
  netease   NetEase Cloud Music's lyrics search (type 1006), which does look in the lyrics
  ytmusic   YouTube Music's song search, which finds many songs by a line of their lyrics

A song found online by NetEase or YouTube Music only counts once its lyrics (LRCLIB, else
YouTube Music's own) really hold the words: they also tell the line, and when they are synced,
when it is sung, so the song can start just before it. Songs found on more than one source are
shown once; the best matches come first, at most MAX_RESULTS.

A song found only on LRCLIB or NetEase is matched to a YouTube Music upload with the scoring in
matching.py (like an imported Spotify song) once it is on screen or clicked, not all at once.
"""

import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from itertools import chain
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from . import localfiles, lyrics, matching, ytmusic
from .i18n import tr
from .lru import BoundedCache

MAX_RESULTS = 20
MIN_SCORE = 0.6         # how well a line must match the words typed (0..1) to be shown
TYPO_WEIGHT = 0.8       # a word one letter off counts for this much of a word
MIN_QUERY_WORDS = 2     # fewer words (or MIN_QUERY_CHARS letters) say too little to search lyrics
MIN_QUERY_CHARS = 6
LYRIC_MIN_WORDS = 5     # an unquoted search this long, naming no artist, may be a line of a song
WINDOW_LINES = 3        # the words typed may run over into the next lines
LEAD_MS = 2000          # start this long before the line found, to hear it come in
MIN_START_MS = 4000     # a line this near the start: play the song from the beginning
MAX_DRIFT_MS = 5000     # synced lyrics of a cut this much longer or shorter fall elsewhere in the song
YTM_CANDIDATES = 4      # YouTube Music songs whose lyrics are checked per search
NETEASE_CANDIDATES = 3  # NetEase songs (already matched on their lyrics) looked up on LRCLIB for timing
RESOLVE_AT_ONCE = 2     # matches to YouTube Music running at the same time
ORIGINS = ("download", "file", "recent", "lrclib", "netease", "ytmusic")  # ties: this order wins

APOSTROPHES = re.compile(r"['’`]")
ASCII_LYRIC_CHARS = str.maketrans({chr(c): " " for c in range(128)
                                  if not (chr(c).isalnum() or chr(c).isspace() or c == ord("_"))}
                                 | {"'": None, "`": None})
QUOTED = re.compile(r'^\s*["“”„«‘’\'](.+?)["“”»‘’\']\s*$', re.S)
LINK = re.compile(r"https?://|www\.|\w\.(?:com|net|org|ly|be)/", re.I)
SPACE = re.compile(r"(\s+)")

_lyrics_cache = BoundedCache(200)  # (title, artist) of an online song -> its lyrics (or None)


# ---- matching words to lines -----------------------------------------------------------

def normalize(text: str) -> str:
    """For comparing lyrics: no case, accents or punctuation; "don't" is "dont"."""
    return matching.normalize(APOSTROPHES.sub("", text or ""))


def words(text: str) -> list[str]:
    if text and text.isascii():
        return text.lower().translate(ASCII_LYRIC_CHARS).split()
    return normalize(text).split()


def unquote(query: str) -> str:
    """The words typed, without the quotes around them ("…" asks for a line of lyrics)."""
    m = QUOTED.match(query or "")
    return (m.group(1) if m else query or "").strip()


def _within(a: str, b: str, limit: int) -> bool:
    """`a` turns into `b` with at most `limit` letters added, dropped or changed."""
    if abs(len(a) - len(b)) > limit:
        return False
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
        if min(cur) > limit:
            return False
        prev = cur
    return prev[-1] <= limit


def _close(typed: str, word: str) -> float:
    """1 for the same word, TYPO_WEIGHT for a small typo in a longer one, else 0."""
    if typed == word:
        return 1.0
    limit = 2 if len(typed) >= 8 else 1
    if min(len(typed), len(word)) < 4 or abs(len(typed) - len(word)) > limit:
        return 0.0
    if typed[0] != word[0] and typed[-1] != word[-1]:
        return 0.0
    return TYPO_WEIGHT if _within(typed, word, limit) else 0.0


class _PreparedLyrics:
    def __init__(self, texts: tuple[str, ...]):
        combined = "\n".join(texts)
        if combined.isascii() and combined.count("\n") == len(texts) - 1:
            # Translate a whole song when its line breaks only come from the join.
            lines = combined.lower().translate(ASCII_LYRIC_CHARS).split("\n")
        else:
            lines = [normalize(text) for text in texts]
        self.tokens = [(i, line) for i, text in enumerate(lines) if (line := text.split())]
        flat = list(chain.from_iterable(line for _, line in self.tokens))
        self.pool = set(flat)
        self.joined = " ".join(flat)


@lru_cache(maxsize=8192)
def _prepare_lyrics(texts: tuple[str, ...]) -> _PreparedLyrics:
    """The searchable words, shared even when the same lyrics are read back as a new dict."""
    return _PreparedLyrics(texts)


@lru_cache(maxsize=16384)
def _word_matches(query: tuple[str, ...], word: str) -> int:
    """One bit for each position in the query that this word can match."""
    return sum(1 << i for i, q in enumerate(query) if _close(q, word))


def _coverage(query: tuple[str, ...], pool: set[str], covered: int) -> float:
    """How much of the query is present in any order, with exact words counting for more."""
    return sum(1.0 if q in pool else TYPO_WEIGHT if covered & (1 << i) else 0.0
               for i, q in enumerate(query)) / len(query)


def _window_score(query: tuple[str, ...], joined: str, window: list[str],
                  masks: dict[str, int], covered: int) -> tuple[float, list[int]]:
    """(0..1, positions of the words that matched) for the words typed against a run of lyrics."""
    text = " ".join(window)
    start = f" {text} ".find(f" {joined} ")
    if start >= 0:  # the line, word for word
        first = text[:start].count(" ") if start else 0
        return 1.0, list(range(first, first + len(query)))
    if len(query) == 1:
        # one word, or a script written without spaces (Chinese, Japanese): a part of a word
        if joined in text:
            return 0.95, [j for j, w in enumerate(window) if joined in w or w in joined]
    pos, ordered, hits = 0, 0.0, []
    for i, q in enumerate(query):  # the words in the order typed
        bit = 1 << i
        for j in range(pos, len(window)):
            word = window[j]
            if masks.get(word, 0) & bit:
                ordered += 1.0 if q == word else TYPO_WEIGHT
                hits.append(j)
                pos = j + 1
                break
    gaps = sum(1 for a, b in zip(hits, hits[1:]) if b - a > 1)
    score = 0.5 * _coverage(query, set(window), covered) + 0.5 * ordered / len(query) - min(0.2, 0.05 * gaps)
    return min(0.99, max(0.0, score)), hits


def _pieces(text: str) -> list[tuple[str, list[str]]]:
    """The line cut at its spaces, each piece with its words as compared (some have none: "-")."""
    return [(p, [] if p.isspace() else words(p)) for p in SPACE.split(text) if p]


def segments(text: str, hit_words: set[int]) -> list[dict]:
    """[{"text", "hit"}] for a line, `hit` on the pieces holding the words at those positions
    (and on the spaces between two of them, so a run of words found stands out as one)."""
    marks, n = [], 0
    for piece, found in _pieces(text):
        marks.append((piece, None if piece.isspace() else any(n + k in hit_words for k in range(len(found)))))
        n += len(found)
    out = []
    for i, (piece, hit) in enumerate(marks):
        if hit is None:
            hit = 0 < i < len(marks) - 1 and bool(marks[i - 1][1]) and bool(marks[i + 1][1])
        if out and out[-1]["hit"] == hit:
            out[-1]["text"] += piece
        else:
            out.append({"text": piece, "hit": hit})
    return out


def match_lyrics(query: str, data: dict | None) -> dict | None:
    """Where the words typed are in these lyrics ({"synced", "lines"}), or None:
    {"score", "line", "lineSegments", "context", "contextSegments", "contextAfter", "timeMs"}.
    The context is the line after the one found (before it, for the last line); timeMs is -1
    when the lyrics are not synced."""
    typed = tuple(words(query))
    if not typed or not data:
        return None
    return _match_lyrics(typed, " ".join(typed), data)


def _line_text(line: dict) -> str:
    """The searchable text of a lyric line, including its backing vocal when present."""
    text = (line.get("text") or "").strip()
    bg = ((line.get("bg") or {}).get("text") or "").strip()
    if text and bg:
        return f"{text} ({bg})"
    return text or bg


def _match_lyrics(typed: tuple[str, ...], joined: str, data: dict) -> dict | None:
    raw = tuple(data.get("lines") or ())
    prepared = _prepare_lyrics(tuple(_line_text(line) for line in raw))
    pool = prepared.pool
    if not pool:
        return None
    count = len(typed)
    exact = sum(q in pool for q in typed)
    # The typed phrase can start or end inside a word.
    needs_typos = exact / count < MIN_SCORE and joined not in prepared.joined
    if needs_typos:
        missing_long = sum(q not in pool for q in typed if len(q) >= 4)
        possible = (exact + TYPO_WEIGHT * missing_long) / count
        if round(possible, 3) < MIN_SCORE:
            return None  # even allowing typos, too few of the words can be in the song

    masks = {word: mask for word in pool if (mask := _word_matches(typed, word))}
    if needs_typos:
        covered = 0
        for mask in masks.values():
            covered |= mask
        if _coverage(typed, pool, covered) < MIN_SCORE:
            return None  # not even the words are in the song

    line_masks = []
    tokens = prepared.tokens
    for _, line in tokens:
        covered = 0
        for word in line:
            covered |= masks.get(word, 0)
        line_masks.append(covered)

    best = None  # (score, -spread, line index, hits as (line, word))
    min_hits = (MIN_SCORE - 0.001) * count  # leave room for rounding the score
    min_words = count + 2
    last = len(tokens) - 1
    for i, (_, first) in enumerate(tokens):
        k, covered, size = i, line_masks[i], len(first)
        while size < min_words and k < last and k - i < WINDOW_LINES - 1:
            k += 1
            covered |= line_masks[k]
            size += len(tokens[k][1])
        # Even giving typos full credit, too few words are in this window.
        if count > 1 and covered.bit_count() < min_hits:
            continue
        window, owner = [], []
        for j in range(i, k + 1):
            line = tokens[j][1]
            window += line
            owner += [(j, n) for n in range(len(line))]
        score, hits = _window_score(typed, joined, window, masks, covered)
        if not hits:
            continue
        where = [owner[h] for h in hits]
        if where[0][0] != i:
            continue  # the match starts on a later line: that line's own window has it
        key = (round(score, 3), -(where[-1][0] - i), -i)
        if best is None or key > best[0]:
            best = (key, i, where)
    if best is None or best[0][0] < MIN_SCORE:
        return None
    (score, _spread, _), i, where = best
    after = i + 1 < len(tokens)
    ctx = i + 1 if after else i - 1
    on = lambda k: {n for line, n in where if line == k}  # noqa: E731
    synced = bool(data.get("synced"))
    line = raw[tokens[i][0]]
    line_text = _line_text(line)
    context = _line_text(raw[tokens[ctx][0]]) if 0 <= ctx < len(tokens) else ""
    return {"score": score, "line": line_text, "lineSegments": segments(line_text, on(i)),
            "context": context, "contextSegments": segments(context, on(ctx)) if context else [],
            "contextAfter": after, "timeMs": int(line.get("t", 0)) if synced else -1}


def same_cut(a_ms: int, b_ms: int) -> bool:
    """Two lengths (ms) of what may be the same recording; an unknown length tells nothing."""
    return not a_ms or not b_ms or abs(a_ms - b_ms) <= MAX_DRIFT_MS


def start_position(hit: dict, track: dict | None = None) -> int:
    """Where to start the song found (ms): a little before the line, when the lyrics are synced
    and timed for this cut of the song; otherwise (or for a line near the start) from 0."""
    t = hit.get("timeMs", -1)
    if t is None or t < 0:
        return 0
    if not same_cut((track or {}).get("durationMs") or 0, hit.get("lyricsMs") or 0):
        return 0  # e.g. a music video with an intro: the line is sung later than the lyrics say
    start = t - LEAD_MS
    return start if start >= MIN_START_MS else 0


# ---- "is this a line of a song?" -------------------------------------------------------

def looks_like_lyric(query: str, results: dict | None = None) -> bool:
    """Offer a lyrics search for this search? Yes in quotes ("i threw a wish in the well"), or
    when it is long and the normal search found no artist or title it names. Links never."""
    q = (query or "").strip()
    if not q or LINK.search(q):
        return False
    if QUOTED.match(q):
        return len(words(unquote(q))) >= MIN_QUERY_WORDS
    typed = words(q)
    if len(typed) < LYRIC_MIN_WORDS or results is None:
        return False
    padded = f" {' '.join(typed)} "
    names = [c.get("name", "") for c in (results.get("artists") or [])[:3]]
    for t in (results.get("tracks") or [])[:3]:
        names += matching.split_artists(t.get("artists", ""))
        title = normalize(matching.clean_title(t.get("name", "")))
        if title and f" {title} " in padded and len(title.split()) >= len(typed) * 0.6:
            return False  # the title of a song, typed out
    return not any(n and f" {n} " in padded for n in map(normalize, names))


# ---- results -------------------------------------------------------------------------

def song_key(name: str, artists: str) -> str:
    """The same song from any source: its title and first artist, compared loosely."""
    first = matching.split_artists(artists or "")
    return normalize(matching.clean_title(name or "")) + "|" + (first[0] if first else "")


def make_hit(track: dict, data: dict, match: dict, origin: str, playable: bool) -> dict:
    """A result: the song (`track`, empty until matched when not `playable`), its lyrics match
    and where it was found."""
    return {"key": song_key(track.get("name", ""), track.get("artists", "")),
            "name": track.get("name", ""), "artists": track.get("artists", ""),
            "album": track.get("album", ""), "durationMs": track.get("durationMs") or 0,
            "lyricsMs": data.get("durationMs") or track.get("durationMs") or 0,
            "origin": origin, "local": origin in ("download", "file", "recent"),
            "track": dict(track) if playable else {}, **match}


def _rank_key(hit: dict):
    return (-round(hit["score"], 2), not hit["local"], hit["timeMs"] < 0, not hit["track"],
            ORIGINS.index(hit["origin"]) if hit["origin"] in ORIGINS else len(ORIGINS))


def rank(hits: list[dict], limit: int = MAX_RESULTS) -> list[dict]:
    """Best matches first, each song once (the best copy, given the playable track or the timing
    another copy has), at most `limit`."""
    best: dict[str, dict] = {}
    for hit in sorted(hits, key=_rank_key):
        kept = best.get(hit["key"])
        if kept is None:
            best[hit["key"]] = dict(hit)
            continue
        if not kept["track"] and hit["track"]:
            kept["track"] = hit["track"]
        if kept["timeMs"] < 0 <= hit["timeMs"] and kept["line"] == hit["line"]:
            kept["timeMs"], kept["lyricsMs"] = hit["timeMs"], hit["lyricsMs"]
    return sorted(best.values(), key=_rank_key)[:limit]


def search_local(query: str, entries) -> list[dict]:
    """Results among (track, lyrics, origin) Senada has on this computer."""
    typed = tuple(words(query))
    if not typed:
        return []
    joined = " ".join(typed)
    out = []
    for track, data, origin in entries:
        found = _match_lyrics(typed, joined, data) if data else None
        if found:
            out.append(make_hit(track, data, found, origin, playable=True))
    return out


# ---- online --------------------------------------------------------------------------

def _from_lrclib(record: dict) -> tuple[dict, dict | None]:
    track = {"name": record.get("trackName") or record.get("name") or "", "artists": record.get("artistName") or "",
             "album": record.get("albumName") or "", "durationMs": round((record.get("duration") or 0) * 1000)}
    if record.get("syncedLyrics"):
        return track, {"synced": True, "lines": lyrics.parse_lrc(record["syncedLyrics"])}
    if record.get("plainLyrics"):
        return track, lyrics._plain(record["plainLyrics"])
    return track, None


def lrclib_candidates(query: str) -> list[tuple[dict, dict | None]]:
    return [_from_lrclib(r) for r in lyrics._lrclib("/search", q=query) or [] if not r.get("instrumental")]


def netease_candidates(query: str) -> list[tuple[dict, dict | None]]:
    """Songs whose lyrics hold the words, with those lyrics (as plain lines)."""
    found = lyrics._get_json("https://music.163.com/api/search/get", lyrics.NETEASE_HEADERS,
                             urllib.parse.urlencode({"s": query, "type": 1006, "limit": 10}).encode()) or {}
    out = []
    for s in (found.get("result") or {}).get("songs") or []:
        text = s.get("lyrics")
        text = text.get("txt", "") if isinstance(text, dict) else "\n".join(text) if isinstance(text, list) else ""
        track = {"name": s.get("name", ""), "artists": ", ".join(a.get("name", "") for a in s.get("artists") or []),
                 "album": (s.get("album") or {}).get("name", ""), "durationMs": s.get("duration") or 0}
        out.append((track, lyrics._plain(text) if text.strip() else None))
    return out


def lyrics_of(track: dict) -> dict | None:
    """The lyrics of an online song: LRCLIB, else YouTube Music's own (for a YouTube Music song)."""
    key = (normalize(track.get("name", "")), normalize(track.get("artists", "")), track.get("id", ""))
    if key in _lyrics_cache:
        return _lyrics_cache[key]
    found = None
    try:
        found = lyrics.fetch_lrclib(track)
    except (OSError, ValueError):
        pass
    if not (found and found.get("lines")) and track.get("id"):
        try:
            found = lyrics.fetch_ytmusic({**track, "videoId": track["id"]})
        except (OSError, ValueError, ytmusic.YTMusicError):
            found = None
    found = found if found and found.get("lines") else None
    _lyrics_cache[key] = found
    return found


def search_online(query: str) -> list[dict]:
    """Results from LRCLIB, NetEase and YouTube Music (blocking). Raises when no source answered."""
    sources = {"lrclib": lrclib_candidates, "netease": netease_candidates,
               "ytmusic": lambda q: [(t, None) for t in ytmusic.search_tracks(q)[:YTM_CANDIDATES]]}
    found, errors = {}, []
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="senada-lyricsearch") as pool:
        futures = {name: pool.submit(fn, query) for name, fn in sources.items()}
        for name, f in futures.items():
            try:
                found[name] = f.result()
            except Exception as e:  # one source down: the others still answer
                errors.append(e)
    if not found and errors:
        raise errors[0]
    hits, todo, seen = [], [], set()
    for name in ("lrclib", "netease", "ytmusic"):
        for track, data in found.get(name, []):
            key = song_key(track["name"], track["artists"])
            match = match_lyrics(query, data) if data else None
            if name == "lrclib":
                if match:
                    hits.append(make_hit(track, {**data, "durationMs": track["durationMs"]}, match, name, False))
                    seen.add(key)
            elif key not in seen and (name == "ytmusic" or match):
                seen.add(key)  # NetEase: matched on its own lyrics, LRCLIB tells when the line is sung
                todo.append((name, track, data, match))
    netease = [t for t in todo if t[0] == "netease"][:NETEASE_CANDIDATES]
    todo = netease + [t for t in todo if t[0] == "ytmusic"]
    with ThreadPoolExecutor(max_workers=4, thread_name_prefix="senada-lyricsearch") as pool:
        fetched = list(pool.map(lambda job: lyrics_of(job[1]), todo))
    for (name, track, data, match), better in zip(todo, fetched):
        better_match = match_lyrics(query, better) if better else None
        if better_match:
            data, match = better, better_match
        if match:
            hits.append(make_hit(track, {**data, "durationMs": track.get("durationMs", 0)}, match, name,
                                 playable=name == "ytmusic"))
    # a song found on LRCLIB or NetEase that YouTube Music's search also had: playable right away
    uploads = {song_key(t["name"], t["artists"]): t for t, _ in found.get("ytmusic", [])}
    for hit in hits:
        upload = uploads.get(hit["key"])
        if not hit["track"] and upload and same_cut(hit["durationMs"], upload.get("durationMs") or 0):
            hit["track"] = dict(upload)
    return hits


# ---- for QML ---------------------------------------------------------------------------

class LyricSearch(QObject):
    """Search → Lyrics: the results, matched to YouTube Music as they come on screen, and played
    from the line found."""
    changed = Signal()         # the words searched, the results and how the search is going
    matchesChanged = Signal()  # a result was matched to YouTube Music (or is being matched)
    toast = Signal(str)

    def __init__(self, worker, player, resolver=None, downloads=None, localfiles=None, lyrics_=None,
                 store=None, parent=None):
        super().__init__(parent)
        self.worker = worker
        self.player = player
        self.resolver = resolver
        self.downloads = downloads
        self.localfiles = localfiles
        self.lyrics = lyrics_
        self.store = store
        self._query = ""
        self._seq = 0
        self._local: list[dict] = []
        self._online: list[dict] = []
        self._hits: list[dict] = []
        self._status = "idle"  # idle | short | loading | ready | error
        self._offline = False
        self._online_cache = BoundedCache(20)  # words typed -> online results
        self._file_lyrics: dict[str, tuple] = {}  # local file uri -> (file times, lyrics)
        self._tracks = BoundedCache(200)  # song key -> its YouTube Music track ({} when none was found)
        self._resolving: set[str] = set()
        self._waiting: list[str] = []
        self._play_when_found = ""

    # ---- properties ----------------------------------------------------------------

    @Property(str, notify=changed)
    def query(self):
        return self._query

    @Property(str, notify=changed)
    def status(self):
        return self._status

    @Property(bool, notify=changed)
    def offline(self):
        """The online search failed: only lyrics on this computer were searched."""
        return self._offline

    @Property("QVariantList", notify=changed)
    def results(self):
        """The songs found, best first (see make_hit and match_lyrics)."""
        return list(self._hits)

    @Property("QVariantMap", notify=matchesChanged)
    def matches(self):
        """Per result key: its "track" (empty until it can be played), "resolving" while it is
        matched to YouTube Music, "missing" when no upload was found, and "startMs". Apart from
        `results`, so the rows stay as they are while the songs are matched one by one."""
        out = {}
        for hit in self._hits:
            key = hit["key"]
            found = self._tracks.get(key)
            track = hit["track"] or found or {}
            out[key] = {"track": track, "resolving": key in self._resolving or key in self._waiting,
                        "missing": not track and found == {}, "startMs": start_position(hit, track or None)}
        return out

    def _emit(self):
        self.changed.emit()
        self.matchesChanged.emit()

    # ---- searching -----------------------------------------------------------------

    @Slot(str, "QVariantMap", bool, result=bool)
    def looksLikeLyric(self, query, results, searched):
        """Offer a lyrics search for this search? `results` are the normal search's, once
        `searched` (see looks_like_lyric)."""
        return looks_like_lyric(query, dict(results or {}) if searched else None)

    @Slot(str)
    def search(self, query):
        query = unquote(query)
        if query == self._query and self._status in ("loading", "ready"):
            return
        self._seq += 1
        seq = self._seq
        self._query = query
        self._local, self._online, self._hits, self._offline = [], [], [], False
        self._waiting.clear()
        self._play_when_found = ""
        if len(words(query)) < MIN_QUERY_WORDS and len(normalize(query).replace(" ", "")) < MIN_QUERY_CHARS:
            self._status = "short" if query else "idle"
            self._emit()
            return
        self._status = "loading"
        self._emit()
        pending = {"local", "online"}

        def finished(part, hits=None, failed=False):
            if seq != self._seq:
                return  # a newer search is under way
            pending.discard(part)
            if part == "local":
                self._local = hits or []
            else:
                self._online = hits or []
                self._offline = failed
            self._hits = rank(self._local + self._online)
            # so the rows' menus (add to queue, like, …) know these songs
            self.player.cache_tracks([h["track"] for h in self._hits if h["track"]])
            if not pending:
                self._status = "error" if failed and not self._hits else "ready"
            self._emit()

        recent = self._recent_entries()
        self.worker.run(lambda: search_local(query, recent + self._disk_entries()),
                        lambda hits: finished("local", hits), lambda e: finished("local", []))
        key = normalize(query)
        if key in self._online_cache:
            finished("online", self._online_cache[key])
            return

        def online_done(hits):
            self._online_cache[key] = hits
            finished("online", hits)
        self.worker.run(lambda: search_online(query), online_done, lambda e: finished("online", [], failed=True))

    @Slot()
    def clear(self):
        self._seq += 1
        self._query, self._status = "", "idle"
        self._local, self._online, self._hits, self._offline = [], [], [], False
        self._waiting.clear()
        self._emit()

    def _recent_entries(self) -> list[tuple]:
        """Lyrics found for the songs played this session (kept in memory by lyrics.py)."""
        if self.lyrics is None or self.store is None:
            return []
        played = {t.get("uri"): t for t in self.store.history(200) if t.get("uri")}
        out, seen = [], set()
        for uri, data in self.lyrics.recent():
            if uri in played and uri not in seen and data.get("lines"):
                seen.add(uri)
                out.append((played[uri], data, "recent"))
        return out

    def _disk_entries(self) -> list[tuple]:
        """Lyrics on this computer: saved with offline songs, and next to (or in) local files.
        Runs on a worker thread; a local file's lyrics are read again only when it changed."""
        out = []
        if self.downloads is not None:
            for track in self.downloads.tracks():
                data = self.downloads.lyrics_for(track.get("uri", ""))
                if data and data.get("lines"):
                    out.append((track, data, "download"))
        if self.localfiles is not None:
            for track in self.localfiles.tracks():
                uri = track.get("uri", "")
                path = localfiles.path_of(uri)
                stamp = (_mtime(path), _mtime(str(Path(path).with_suffix(".lrc")))) if path else (0.0, 0.0)
                cached = self._file_lyrics.get(uri)
                if cached is None or cached[0] != stamp:
                    try:
                        data = self.localfiles.lyrics_for(uri)
                    except Exception:  # an unreadable file has no lyrics to search
                        data = None
                    cached = self._file_lyrics[uri] = (stamp, data)
                if cached[1] and cached[1].get("lines"):
                    out.append((track, cached[1], "file"))
        return out

    # ---- playing ---------------------------------------------------------------------

    def _hit(self, key: str) -> dict | None:
        return next((h for h in self._hits if h["key"] == key), None)

    @Slot(str)
    def resolve(self, key):
        """Match a result found only by its lyrics to a YouTube Music upload (once it is on screen)."""
        hit = self._hit(key)
        if not hit or hit["track"] or key in self._tracks or key in self._resolving or key in self._waiting:
            return
        if self.resolver is None:
            return
        self._waiting.append(key)
        self._pump()
        self.matchesChanged.emit()

    def _pump(self):
        while self._waiting and len(self._resolving) < RESOLVE_AT_ONCE:
            key = self._waiting.pop(0)
            hit = self._hit(key)
            if hit is None:
                continue
            self._resolving.add(key)
            meta = {k: hit[k] for k in ("name", "artists", "album", "durationMs")}

            def job(meta=meta):
                ranked = self.resolver.candidates(meta)
                best = ranked[0] if ranked and ranked[0]["match"]["score"] >= matching.MINIMUM else None
                return {k: v for k, v in best.items() if k != "match"} if best else {}

            def done(track, key=key):
                self._resolving.discard(key)
                self._tracks[key] = track
                if track:
                    self.player.cache_tracks([track])
                if self._play_when_found == key:
                    self._play_when_found = ""
                    if track:
                        self._start(key, track)
                    else:
                        self.toast.emit(tr("This song is not on YouTube Music"))
                self._pump()
                self.matchesChanged.emit()

            def failed(e, key=key):
                self._resolving.discard(key)  # tried again when it comes back on screen or is clicked
                if self._play_when_found == key:
                    self._play_when_found = ""
                    self.toast.emit(tr("Could not find this song: {error}", error=e))
                self._pump()
                self.matchesChanged.emit()

            self.worker.run(job, done, failed)

    @Slot(str)
    def play(self, key):
        """Play a result, from just before the line found when its lyrics are synced."""
        hit = self._hit(key)
        if hit is None:
            return
        track = hit["track"] or self._tracks.get(key)
        if track:
            self._start(key, track)
        elif track == {}:
            self.toast.emit(tr("This song is not on YouTube Music"))
        else:
            self._play_when_found = key
            if key in self._waiting:  # clicked: it goes first
                self._waiting.remove(key)
                self._waiting.insert(0, key)
            self.resolve(key)
            self.toast.emit(tr("Finding “{name}” on YouTube Music…", name=hit["name"]))

    def _start(self, key: str, track: dict):
        hit = self._hit(key) or {}
        self.player.play_from(track, start_position(hit, track))


def _mtime(path: str) -> float:
    try:
        return os.stat(path).st_mtime
    except OSError:
        return 0.0
