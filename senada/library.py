"""Library browsing for QML: home, collections, search and the local library.

The catalog comes from YouTube Music (no account); liked songs, own playlists,
saved albums/playlists and history are stored locally.
"""

import re
import time
import urllib.parse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from . import discover, imports, links, localfiles, matching, ytmusic
from .catalog import Catalog
from .i18n import tr, trn
from .store import LocalStore

YT_LINK_RE = re.compile(r"(?:music\.)?youtube\.com/|youtu\.be/")
YT_IMPORT_LIMIT = 5000  # YouTube's own playlist limit
# lists that only exist for a signed-in account: Liked Music, Liked videos, Watch later, Episodes
YT_ACCOUNT_LISTS = ("LM", "LL", "WL", "SE")
DISCOVER_TTL = 600  # seconds the Search page recommendations stay before they are made again


class ImportLinkError(Exception):
    pass


def best_artist(names: str, cards: list[dict]) -> dict | None:
    """The first artist of a song's "A, B" list among the cards a search for that list found.

    A name can hold a comma itself ("Tyler, The Creator", "Earth, Wind & Fire"), so the list is
    not split: the card whose name the list starts with (case, accents and punctuation aside)
    wins, the longest one if several do. Otherwise the first card."""
    full = matching.normalize(names)
    starts = [c for c in cards if (n := matching.normalize(c.get("name", "")))
              and (full == n or full.startswith(n + " "))]
    if starts:
        return max(starts, key=lambda c: len(matching.normalize(c["name"])))
    return cards[0] if cards else None


def _yt_link(text: str, list_first: bool = False) -> tuple[str, str] | None:
    """(kind, id) for a YouTube / YouTube Music link. `list_first`: a song played from a
    playlist (watch?v=…&list=…) stands for the playlist (for importing)."""
    if not YT_LINK_RE.search(text):
        return None
    url = urllib.parse.urlparse(text if "://" in text else "https://" + text)
    q = urllib.parse.parse_qs(url.query)
    if list_first and q.get("list"):
        return "playlist", q["list"][0]
    if url.netloc.endswith("youtu.be"):
        return ("track", url.path.strip("/")) if url.path.strip("/") else None
    if url.path.startswith("/watch") and q.get("v"):
        return "track", q["v"][0]
    if q.get("list"):
        return "playlist", q["list"][0]
    m = re.match(r"/browse/(MPREb_[\w-]+)", url.path)
    if m:
        return "album", m.group(1)
    m = re.match(r"/channel/(UC[\w-]+)", url.path)
    if m:
        return "artist", m.group(1)
    return None


def youtube_collection(kind: str, cid: str) -> dict:
    """A public or unlisted YouTube Music / YouTube playlist (or album) ready to import."""
    if cid.upper() in YT_ACCOUNT_LISTS:
        raise ImportLinkError(tr("Liked songs and other lists of your YouTube account need a login, which Senada does not use. "
                                 "Copy the songs into a playlist, make it public or unlisted, and import that link."))
    if cid.startswith("RD") and not cid.startswith("RDCLAK"):  # mixes are made for each listener (RDCLAK = editorial)
        raise ImportLinkError(tr("A YouTube mix cannot be imported: it changes for every listener. Save it as a playlist first."))
    unreachable = tr("YouTube Music could not open this playlist (make sure it is public or unlisted).")
    try:
        page = ytmusic.album(cid) if kind == "album" else ytmusic.playlist(cid, limit=YT_IMPORT_LIMIT)
    except ytmusic.YTMusicError as e:
        if "HTTP" in str(e):
            raise ImportLinkError(unreachable) from e
        raise
    if not page.get("tracks"):
        raise ImportLinkError(unreachable)
    source = (f"https://music.youtube.com/browse/{cid}" if kind == "album"
              else f"https://music.youtube.com/playlist?list={cid}")
    page = {**page, "source": source}
    if cid.startswith("OLAK5uy_"):   # the songs of an album: name the album's own page too
        albums = {t.get("albumId") for t in page["tracks"]} - {"", None}
        if len(albums) == 1:
            page["sameAs"] = f"https://music.youtube.com/browse/{albums.pop()}"
    return page


def _source_link(source: str) -> tuple | None:
    """(service, kind, id) of the link a playlist was imported from, however the link is written."""
    found = imports.parse(source)
    if found:
        service, kind, sid = found
        return service.NAME, kind, sid
    yt = _yt_link(source, list_first=True)
    return ("YouTube Music", *yt) if yt else None


def _source_key(source: str) -> tuple | None:
    """_source_link, the same for links that lead to one thing (an album in two countries)."""
    found = imports.parse(source)
    identity = getattr(found[0], "identity", None) if found else None
    return (found[0].NAME, found[1], identity(*found[1:])) if identity else _source_link(source)


def _source_reader(source: str) -> tuple | None:
    """(service name, function that reads its page now) for the link a playlist was imported from."""
    found = imports.parse(source)
    if found:
        service, kind, sid = found
        return (service.NAME, lambda: imports.fetch(service, kind, sid)) if kind != "track" else None
    yt = _yt_link(source, list_first=True)
    return ("YouTube Music", lambda: youtube_collection(*yt)) if yt and yt[0] in ("playlist", "album") else None


def format_m3u(name: str, tracks: list[dict], path_lookup=None) -> str:
    """Serialize tracks to an extended M3U8 playlist."""
    clean_name = str(name or "Playlist").replace("\r", " ").replace("\n", " ").strip()
    lines = ["#EXTM3U", f"#PLAYLIST:{clean_name}"]
    for t in tracks or []:
        if not isinstance(t, dict):
            continue
        uri = str(t.get("uri") or "")
        loc = path_lookup(uri) if path_lookup else None
        if not loc and uri.startswith("local:file:"):
            loc = localfiles.path_of(uri)
        if not loc and uri.startswith("yt:track:"):
            loc = f"https://music.youtube.com/watch?v={uri.split(':', 2)[2]}"
        if not loc:
            loc = uri
        if not loc:
            continue
        dur_ms = int(t.get("durationMs") or 0)
        dur_s = round(dur_ms / 1000) if dur_ms > 0 else -1
        title = str(t.get("name") or "").replace("\r", " ").replace("\n", " ").strip()
        artists = str(t.get("artists") or "").replace("\r", " ").replace("\n", " ").strip()
        label = f"{artists} - {title}" if artists and title else (title or artists or loc)
        lines.append(f"#EXTINF:{dur_s},{label}")
        lines.append(str(loc))
    return "\n".join(lines) + "\n"


def parse_m3u(text: str) -> tuple[str, list[dict]]:
    """Parse an M3U/M3U8 playlist into (playlist_name, [{type, ...}])."""
    name = ""
    items = []
    pending_title, pending_artists, pending_dur = "", "", 0
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#PLAYLIST:"):
            name = line.split(":", 1)[1].strip()
            continue
        if line.startswith("#EXTINF:"):
            meta = line[len("#EXTINF:"):]
            dur_part, _, label = meta.partition(",")
            try:
                sec = float(dur_part.strip())
                pending_dur = max(0, int(sec * 1000)) if sec > 0 else 0
            except ValueError:
                pending_dur = 0
            label = label.strip()
            if " - " in label:
                pending_artists, pending_title = [p.strip() for p in label.split(" - ", 1)]
            else:
                pending_artists, pending_title = "", label
            continue
        if line.startswith("#"):
            continue
        yt = _yt_link(line)
        if yt and yt[0] == "track":
            items.append({"type": "yt", "uri": f"yt:track:{yt[1]}", "id": yt[1],
                          "name": pending_title, "artists": pending_artists, "durationMs": pending_dur})
        elif line.startswith("yt:track:"):
            vid = line.split(":", 2)[2]
            items.append({"type": "yt", "uri": line, "id": vid,
                          "name": pending_title, "artists": pending_artists, "durationMs": pending_dur})
        elif line.startswith("local:file:"):
            items.append({"type": "path", "path": localfiles.path_of(line),
                          "name": pending_title, "artists": pending_artists, "durationMs": pending_dur})
        else:
            items.append({"type": "path", "path": line,
                          "name": pending_title, "artists": pending_artists, "durationMs": pending_dur})
        pending_title, pending_artists, pending_dur = "", "", 0
    return name, items


class Library(QObject):
    meChanged = Signal()
    playlistsChanged = Signal()
    homeChanged = Signal()
    recentChanged = Signal()
    likedChanged = Signal()
    savedChanged = Signal()
    loaded = Signal(str, "QVariantMap")  # page key, data
    searchFinished = Signal(str, "QVariantMap")  # query, results
    suggestionsChanged = Signal()
    searchHistoryChanged = Signal()
    discoverChanged = Signal()
    artistFound = Signal(str)  # YouTube Music artist id for findArtist()
    playlistCreated = Signal(str)  # id of a playlist to show: new, or updated by importing its link again
    matchCandidatesReady = Signal(str, "QVariantList")  # uri, scored YouTube Music candidates
    toast = Signal(str)

    def __init__(self, store: LocalStore, catalog: Catalog, worker, session, player=None, resolver=None, parent=None):
        super().__init__(parent)
        self.resolver = resolver
        self.store = store
        self.catalog = catalog
        self.worker = worker
        self.session = session
        self.player = player
        self._home = {"sections": [], "loading": True, "error": ""}
        self._recent = store.history(12)
        self._playlists = []
        self._own = []
        self._liked_rev = 0
        self._saved_rev = 0
        self._suggestions = []
        self._suggest_seq = 0
        self._discover = {"tracks": [], "artists": [], "albums": [], "personal": False, "loading": False, "error": ""}
        self._discover_seeds = None
        self._discover_at = 0.0
        self._artist_ids = {}      # normalised name -> artist id found by findArtist()
        self._artist_request = 0
        self.dailymixes = None     # set by main: the Daily Mixes, made again when Home loads
        session.changed.connect(self.meChanged)
        if player is not None:
            player.likedChanged.connect(lambda *_: self._bump_liked())
            player.historyChanged.connect(self._refresh_recent)
            player.trackMatched.connect(self._on_track_matched)
        self._refresh_playlists()

    # ---- properties --------------------------------------------------------

    @Property("QVariantMap", notify=meChanged)
    def me(self):
        return {"id": "local", "name": self.session.displayName, "image": ""}

    @Property("QVariantList", notify=playlistsChanged)
    def playlists(self):
        """Sidebar entries: own playlists, then saved albums/playlists."""
        return self._playlists

    @Property("QVariantList", notify=playlistsChanged)
    def ownPlaylists(self):
        return self._own

    @Property("QVariantMap", notify=homeChanged)
    def home(self):
        return self._home

    @Property("QVariantList", notify=recentChanged)
    def recent(self):
        """Recently played tracks (kept apart from `home` so a track change doesn't rebuild the shelves)."""
        return self._recent

    @Property("QVariantMap", notify=discoverChanged)
    def discover(self):
        """Songs, artists and albums recommended on the Search page (see discover.py)."""
        return self._discover

    @Property(int, constant=True)
    def matchThreshold(self):
        """Imported tracks matched below this score get a "check me" badge."""
        return matching.ACCEPT

    @Property(int, notify=likedChanged)
    def likedRevision(self):
        return self._liked_rev

    @Property(int, notify=likedChanged)
    def likedCount(self):
        return len(self.store.liked())

    @Property("QVariantList", notify=likedChanged)
    def likedPreview(self):
        """The most recently liked songs, for the home page."""
        tracks = self.store.liked()[:6]
        self._cache(tracks)
        return tracks

    @Property(int, notify=savedChanged)
    def savedRevision(self):
        return self._saved_rev

    @Property("QVariantList", notify=suggestionsChanged)
    def suggestions(self):
        return list(self._suggestions)

    @Property("QVariantList", notify=searchHistoryChanged)
    def searchHistory(self):
        if hasattr(self.store, "search_history"):
            items = self.store.search_history()
            return items if isinstance(items, list) else []
        return []

    def reload(self):
        """The whole library was replaced (a backup restored): everything shown from it follows."""
        self._bump_liked()
        self._saved_rev += 1
        self.savedChanged.emit()
        self.searchHistoryChanged.emit()
        self.refreshAll()

    # ---- internal ----------------------------------------------------------

    def _bump_liked(self):
        self._liked_rev += 1
        self.likedChanged.emit()

    def _refresh_playlists(self):
        own = []
        for p in self.store.playlists():
            full = self.store.playlist(p["id"]) or {}
            cover = next((t for t in full.get("tracks", []) if t.get("imageSmall")), {})
            own.append({"kind": "playlist", "id": p["id"], "uri": f"senada:playlist:{p['id']}", "name": p["name"],
                        "subtitle": tr("My playlist") + " • " + trn("{n} song", "{n} songs", p["count"]), "count": p["count"], "local": True,
                        "imported": bool(p.get("source")),
                        "imageSmall": cover.get("imageSmall", ""), "image": cover.get("image", ""),
                        "imageLarge": cover.get("imageLarge", "")})
        saved = []
        for s in self.store.saved():
            label = {"album": tr("Album"), "playlist": tr("Playlist"), "artist": tr("Artist")}.get(s["kind"], "")
            sub = s.get("subtitle", "")
            saved.append({**s, "subtitle": " • ".join(x for x in (label, sub if sub != label else "") if x)})
        self._own = own
        self._playlists = own + saved
        self.playlistsChanged.emit()

    def _refresh_recent(self):
        self._recent = self.store.history(12)
        self._cache(self._recent)  # so "Lanjut dengar" can replay them after a restart
        self.recentChanged.emit()

    def _cache(self, tracks):
        if self.player is not None:
            self.player.cache_tracks(tracks or [])

    # ---- home ----------------------------------------------------------------

    @Slot()
    def refreshAll(self):
        self._refresh_playlists()
        self._refresh_recent()
        self._home = {**self._home, "loading": True, "error": ""}
        self.homeChanged.emit()
        self.meChanged.emit()
        if self.dailymixes is not None:
            self.dailymixes.refresh()

        def ok(sections):
            for s in sections:
                self._cache(s.get("tracks"))
            self._home = {**self._home, "sections": sections, "loading": False, "error": ""}
            self.homeChanged.emit()

        def fail(e):
            self._home = {**self._home, "loading": False, "error": str(e)}
            self.homeChanged.emit()

        self.worker.run(ytmusic.home, ok, fail)

    # ---- pages ---------------------------------------------------------------

    @Slot(str, str)
    def load(self, kind, item_id):
        key = f"{kind}:{item_id}"

        def on_done(data):
            if isinstance(data, dict):
                self._cache(data.get("tracks"))
                data = {**data, "saved": self.store.is_saved(data.get("kind", kind), data.get("id", item_id))}
            self.loaded.emit(key, data)

        self.worker.run(lambda: self.catalog.load(kind, item_id), on_done,
                        lambda e: self.loaded.emit(key, {"error": str(e)}))

    # ---- recommendations ---------------------------------------------------------

    @Slot(bool)
    def refreshDiscover(self, force=False):
        """Make the recommendations, unless the ones there are recent and the listening behind
        them has not changed (`force`: make them again anyway)."""
        if self._discover["loading"]:
            return
        history, liked = self.store.history(30), self.store.liked()[:30]
        picked = discover.seeds(history, liked)
        have = self._discover["tracks"] or self._discover["artists"] or self._discover["albums"]
        recent = time.monotonic() - self._discover_at < DISCOVER_TTL
        if not force and have and (recent or picked == self._discover_seeds):
            return
        self._discover = {**self._discover, "loading": True, "error": ""}
        self.discoverChanged.emit()
        home_sections = list(self._home.get("sections") or [])
        played = {t["uri"] for t in history[:10] if t.get("uri")}

        def ok(found):
            self._cache(found["tracks"])
            self._discover = {**found, "loading": False, "error": ""}
            self._discover_seeds, self._discover_at = picked, time.monotonic()
            self.discoverChanged.emit()

        def fail(e):
            self._discover = {**self._discover, "loading": False, "error": str(e)}
            self.discoverChanged.emit()

        self.worker.run(lambda: discover.build(picked, home_sections, played), ok, fail)

    # ---- artist by name -----------------------------------------------------------

    @Slot(str)
    def findArtist(self, names):
        """The artist page for a song that has no YouTube Music artist id (songs imported from
        Spotify): look the first artist up by name; artistFound gives the id to open."""
        name = (names or "").strip()
        key = matching.normalize(name)
        if not key:
            return
        if key in self._artist_ids:
            self.artistFound.emit(self._artist_ids[key])
            return
        self._artist_request += 1
        request = self._artist_request

        def ok(card):
            if request != self._artist_request:  # another artist was clicked meanwhile
                return
            if card:
                self._artist_ids[key] = card["id"]
                self.artistFound.emit(card["id"])
            else:
                self.toast.emit(tr("{name} was not found on YouTube Music.", name=name))

        self.worker.run(lambda: best_artist(name, ytmusic.search_artists(name)), ok,
                        lambda e: self.toast.emit(str(e)))

    # ---- search --------------------------------------------------------------

    def _local_search(self, query: str) -> dict:
        """Match tracks and own playlists across local files, downloads, liked songs, and playlists."""
        q = (query or "").strip().lower()
        tokens = [tok for tok in q.split() if tok]
        if not tokens:
            return {"tracks": [], "playlists": []}

        def _safe_list(fn):
            try:
                v = fn()
                return v if isinstance(v, list) else []
            except Exception:
                return []

        lf = getattr(self.catalog, "localfiles", None)
        dl = getattr(self.catalog, "downloads", None)
        own_playlists = _safe_list(self.store.playlists) if hasattr(self.store, "playlists") else []

        playlist_tracks = []
        for p in own_playlists:
            if not isinstance(p, dict):
                continue
            if "tracks" in p:
                playlist_tracks.extend(p.get("tracks") or [])
            elif hasattr(self.store, "playlist") and p.get("id"):
                full = self.store.playlist(p["id"])
                if isinstance(full, dict):
                    playlist_tracks.extend(full.get("tracks") or [])

        sources = [
            _safe_list(lf.tracks) if lf is not None and hasattr(lf, "tracks") else [],
            _safe_list(dl.tracks) if dl is not None and hasattr(dl, "tracks") else [],
            _safe_list(self.store.liked) if hasattr(self.store, "liked") else [],
            playlist_tracks,
        ]

        seen_uris: set[str] = set()
        seen_keys: set[tuple[str, str]] = set()
        scored: list[tuple[tuple[int, str], dict]] = []
        for group in sources:
            for t in group:
                if not isinstance(t, dict):
                    continue
                uri = t.get("uri", "")
                name = str(t.get("name") or "")
                artists = str(t.get("artists") or "")
                album = str(t.get("album") or "")
                hay = f"{name} {artists} {album}".lower()
                if not all(tok in hay for tok in tokens):
                    continue
                key = (name.strip().lower(), artists.strip().lower())
                if (uri and uri in seen_uris) or (any(key) and key in seen_keys):
                    continue
                if uri:
                    seen_uris.add(uri)
                if any(key):
                    seen_keys.add(key)
                nl = name.lower()
                title_hits = sum(1 for tok in tokens if tok in nl)
                rank = (0 if nl == q else 1 if nl.startswith(q) else 2 if q in nl else 3 if title_hits == len(tokens) else 4 if title_hits > 0 else 5)
                scored.append(((rank, -title_hits, nl), dict(t)))
        scored.sort(key=lambda item: item[0])

        matched_playlists = []
        for p in own_playlists:
            if not isinstance(p, dict):
                continue
            pname = str(p.get("name") or "")
            if all(tok in pname.lower() for tok in tokens):
                n_tracks = p.get("count") if "count" in p else len(p.get("tracks") or [])
                matched_playlists.append({
                    "kind": "playlist",
                    "id": p.get("id", ""),
                    "name": pname,
                    "subtitle": trn("{n} song", "{n} songs", int(n_tracks or 0)),
                    "imageSmall": p.get("imageSmall", "") or p.get("image", ""),
                    "image": p.get("image", "") or p.get("imageSmall", ""),
                    "local": True,
                })
        return {"tracks": [item[1] for item in scored[:25]], "playlists": matched_playlists[:12]}

    @Slot(str, result="QVariantMap")
    def localSearch(self, query):
        res = self._local_search(query)
        self._cache(res.get("tracks"))
        return res

    @Slot(str)
    def suggest(self, query):
        q = (query or "").strip()
        self._suggest_seq += 1
        seq = self._suggest_seq
        if len(q) < 2 or q.startswith(("http://", "https://", *imports.SCHEMES)):
            if self._suggestions:
                self._suggestions = []
                self.suggestionsChanged.emit()
            return
        hist_hits = [h for h in self.searchHistory if q.lower() in h.lower()]

        def fetch():
            return ytmusic.suggestions(q)

        def on_done(remote):
            if seq != self._suggest_seq:
                return
            merged, seen = [], set()
            for item in list(hist_hits) + list(remote or []):
                text = str(item).strip()
                if text and text.lower() not in seen:
                    seen.add(text.lower())
                    merged.append(text)
            merged = merged[:8]
            if merged != self._suggestions:
                self._suggestions = merged
                self.suggestionsChanged.emit()

        def on_fail(_e):
            if seq != self._suggest_seq:
                return
            fallback = hist_hits[:8]
            if fallback != self._suggestions:
                self._suggestions = fallback
                self.suggestionsChanged.emit()

        self.worker.run(fetch, on_done, on_fail)

    @Slot(str)
    def addSearchHistory(self, query):
        if hasattr(self.store, "add_search_history"):
            self.store.add_search_history(query)
            self.searchHistoryChanged.emit()

    @Slot(str)
    def removeSearchHistory(self, query):
        if hasattr(self.store, "remove_search_history"):
            self.store.remove_search_history(query)
            self.searchHistoryChanged.emit()

    @Slot()
    def clearSearchHistory(self):
        if hasattr(self.store, "clear_search_history"):
            self.store.clear_search_history()
            self.searchHistoryChanged.emit()

    @Slot(str)
    def search(self, query):
        query = query.strip()
        if not query:
            return
        empty = {"tracks": [], "artists": [], "albums": [], "playlists": []}

        def fetch():
            # a link to a playlist, album or song of Spotify, Apple Music, Deezer, TIDAL or SoundCloud
            # (other links, e.g. to a profile, are searched as text)
            if imports.is_link(query) and (imports.parse(query) or imports.is_short(query)):
                kind, page = imports.read(query)
                if kind == "track":
                    t = page["tracks"][0] if page["tracks"] else None
                    return ytmusic.search(f"{t['artists']} {t['name']}") if t else empty
                key = "albums" if kind == "album" else "playlists"
                return {**empty, "tracks": page["tracks"], key: [self.catalog.card_for(page)]}
            yt = _yt_link(query)
            if yt:
                kind, cid = yt
                if kind == "track":
                    t = ytmusic.track(cid)
                    return {**empty, "tracks": [t] if t else []}
                page = self.catalog.load(kind, cid)
                return {**empty, "tracks": page.get("tracks", [])[:50], kind + "s": [self.catalog.card_for(page)]}
            local = self._local_search(query)
            try:
                res = ytmusic.search(query)
                res["localTracks"] = local["tracks"]
                res["localPlaylists"] = local["playlists"]
                return res
            except ytmusic.YTMusicError as e:
                if local["tracks"] or local["playlists"]:
                    return {
                        **empty,
                        "localTracks": local["tracks"],
                        "localPlaylists": local["playlists"],
                        "offline": True,
                    }
                raise e

        def on_done(r):
            if isinstance(r, dict):
                self._cache(r.get("tracks"))
                self._cache(r.get("localTracks"))
            self.searchFinished.emit(query, r)

        self.worker.run(fetch, on_done, lambda e: self.searchFinished.emit(query, {"error": str(e)}))

    @Slot("QVariantMap", result=str)
    def songLink(self, track):
        """The song's address on YouTube Music or the service it was imported from ("" if none)."""
        return links.track_link(dict(track or {}))

    # ---- liked / saved --------------------------------------------------------

    @Slot(str, result=bool)
    def isLiked(self, uri):
        return self.store.is_liked(uri)

    @Slot(str, str, result=bool)
    def isSaved(self, kind, item_id):
        return self.store.is_saved(kind, item_id)

    @Slot("QVariantMap")
    def toggleSaved(self, info):
        info = dict(info)
        kind, cid = info.get("kind", ""), info.get("id", "")
        if not kind or not cid or cid.startswith("local-"):
            return
        if imports.from_collection_id(cid):   # another service's page: copied into an own playlist
            self.importCollection(info)
            return
        now = not self.store.is_saved(kind, cid)
        if self.store.set_saved(self.catalog.card_for(info), now):
            self._saved_rev += 1
            self.savedChanged.emit()
            self._refresh_playlists()
            self.toast.emit(tr("Saved to Library") if now else tr("Removed from Library"))

    # ---- own playlists ----------------------------------------------------------

    @Slot(str, "QVariantList", result=str)
    def createPlaylist(self, name, tracks):
        pid = self.store.create_playlist(name, [dict(t) for t in tracks or []])
        self._refresh_playlists()
        self.toast.emit(tr("Playlist “{name}” created", name=(name or "").strip() or tr("New playlist")))
        return pid

    @Slot(str, str)
    def renamePlaylist(self, pid, name):
        if self.store.rename_playlist(pid, name):
            self._refresh_playlists()

    @Slot(str)
    def deletePlaylist(self, pid):
        if self.store.delete_playlist(pid):
            self._refresh_playlists()
            self.toast.emit(tr("Playlist deleted"))

    @Slot(str, "QVariantList")
    def addToPlaylist(self, pid, tracks):
        added = self.store.add_to_playlist(pid, [dict(t) for t in tracks or []])
        self._refresh_playlists()
        name = next((p["name"] for p in self._own if p["id"] == pid), "playlist")
        self.toast.emit(tr("Added to “{name}”", name=name) if added else tr("Already in “{name}”", name=name))

    @Slot(str, str)
    def removeFromPlaylist(self, pid, uri):
        if self.store.remove_from_playlist(pid, uri):
            self._refresh_playlists()

    @Slot(str, int, int)
    def moveInPlaylist(self, pid, from_idx, to_idx):
        if self.store.move_in_playlist(pid, int(from_idx), int(to_idx)):
            self._refresh_playlists()

    @Slot(str)
    def dedupePlaylist(self, pid):
        removed = self.store.remove_playlist_duplicates(pid)
        if removed > 0:
            self._refresh_playlists()
            self.toast.emit(trn("Removed {n} duplicate song", "Removed {n} duplicate songs", removed))
        else:
            self.toast.emit(tr("No duplicate songs found"))

    @Slot(str)
    def syncImportedPlaylist(self, pid):
        pl = self.store.playlist(pid)
        source = (pl or {}).get("source", "")
        if not pl or not source:
            self.toast.emit(tr("Only imported playlists can be synced"))
            return
        reader = _source_reader(source)
        if not reader:
            self.toast.emit(tr("Only imported playlists can be synced"))
            return
        service, fetch = reader
        self.toast.emit(tr("Syncing playlist from {service}…", service=service))

        def on_done(info):
            if not (info or {}).get("tracks"):
                self.toast.emit(tr("No songs found when syncing"))
                return
            self._update_from_source(pid, info)

        self.worker.run(fetch, on_done, lambda e: self.toast.emit(str(e)))

    def _playlist_from(self, info: dict) -> str:
        """The id of the newest own playlist imported from this page's link, else from another link
        to the same thing ("" if none)."""
        keys = {_source_key(info.get(k) or "") for k in ("source", "sameAs")} - {None}
        found = [p for p in self.store.playlists() if _source_key(p.get("source", "")) in keys]
        link = _source_link(info.get("source", ""))
        return next((p["id"] for p in found if _source_link(p["source"]) == link), found[0]["id"] if found else "")

    def _update_from_source(self, pid: str, info: dict):
        """Add the songs that are new at an imported playlist's source (info: its page, just read)."""
        added = self.store.add_source_tracks(pid, [dict(t) for t in info.get("tracks") or []])
        if added is None:   # deleted while its source was read
            return
        name = self.store.playlist(pid)["name"]
        if added:
            self._refresh_playlists()
            message = trn("{n} new song added to “{name}”", "{n} new songs added to “{name}”", len(added), name=name)
        else:
            message = tr("No new songs for “{name}”", name=name)
        if not info.get("complete", True):
            message += ". " + tr("Some new songs may not have been read yet.")
        self.toast.emit(message)
        if added:
            self._match(added, quiet=True)

    @Slot("QVariantMap")
    def importCollection(self, info):
        """Import another service's playlist/album page that is open. The page can be some minutes
        old (catalog.py keeps it), so to update a playlist its source is read again."""
        info = dict(info)
        known = self._playlist_from(info)
        if not known or not self._reread(known, info):
            self._import_page(info)

    def _reread(self, pid: str, info: dict) -> bool:
        """Add the new songs of an imported playlist, read now from its own link (False: it
        has none that can be read). `info`: a page of the same songs, used if the reading fails. Not when it is
        of another link: there the same songs can have other ids, and would come in twice."""
        own = self.store.playlist(pid).get("source", "")
        reader = _source_reader(own)
        if not reader:
            return False
        service, fetch = reader

        def failed(e):
            if _source_link(own) == _source_link(info.get("source", "")):
                self._update_and_open(pid, {**info, "complete": False})
            else:
                self.toast.emit(str(e))

        self.toast.emit(tr("Reading the {service} playlist…", service=service))
        self.worker.run(fetch, lambda page: self._update_and_open(pid, page), failed)
        return True

    def _update_and_open(self, pid: str, info: dict):
        if not info.get("tracks"):
            self.toast.emit(tr("No songs to import"))
        elif self.store.playlist(pid):   # not deleted while its source was read
            self._update_from_source(pid, info)
            self.playlistCreated.emit(pid)

    def _import_page(self, info):
        """Copy a page that was just read into an own playlist: a new one, or the one imported from
        it before, which gets the songs that are new."""
        info = dict(info)
        tracks = [dict(t) for t in info.get("tracks") or []]
        if not tracks:
            self.toast.emit(tr("No songs to import"))
            return
        known = self._playlist_from(info)
        if known:
            own = self.store.playlist(known).get("source", "")
            if _source_link(own) == _source_link(info.get("source", "")) or not self._reread(known, info):
                self._update_and_open(known, info)
            return
        name = info.get("name") or tr("Import")
        pid = self.store.create_playlist(name, tracks, source=info.get("source", ""),
                                         description=info.get("description", ""))
        self._refresh_playlists()
        self.toast.emit(trn("{n} song imported into “{name}”", "{n} songs imported into “{name}”", len(tracks), name=name))
        self.playlistCreated.emit(pid)
        self.matchTracks(tracks)

    # ---- matching imported tracks to YouTube Music --------------------------------

    def _store_patches(self, patches: dict):
        if patches and self.store.patch_tracks(patches):
            self._refresh_playlists()
            self._refresh_recent()
            self._bump_liked()

    def _on_track_matched(self, uri, patch):
        self._store_patches({uri: dict(patch)})

    @staticmethod
    def _patch_from(info: dict) -> dict:
        patch = {k: info.get(k) for k in ("imageSmall", "image", "imageLarge") if info.get(k)}
        patch["matchScore"] = info.get("s", 0)
        return patch

    @Slot("QVariantList")
    def matchTracks(self, tracks):
        """Match metadata-only tracks (imported from other services) in the background and fill in their covers."""
        self._match(tracks)

    def _match(self, tracks, quiet=False):
        """quiet: say only what needs a check (the message shown before it stays in view)."""
        if self.resolver is None:
            return
        todo = [dict(t) for t in tracks or [] if not (t.get("uri") or "").startswith("yt:track:")]
        if not todo:
            return
        if not quiet:
            self.toast.emit(trn("Matching {n} song with YouTube Music…", "Matching {n} songs with YouTube Music…", len(todo)))

        def safe_match(t):
            try:
                return self.resolver.match(t)
            except Exception:  # one bad lookup must not stop the batch
                return None

        def job():
            with ThreadPoolExecutor(max_workers=4, thread_name_prefix="senada-match") as pool:
                results = list(pool.map(safe_match, todo))
            patches, weak, missing = {}, 0, 0
            for t, info in zip(todo, results):
                if not info:
                    missing += 1
                    continue
                patches[t["uri"]] = self._patch_from(info)
                weak += info.get("s", 0) < matching.ACCEPT
            return patches, weak, missing

        def done(result):
            patches, weak, missing = result
            self._store_patches(patches)
            if quiet and not weak and not missing:
                return
            parts = [tr("{n} matched", n=len(patches) - weak)]
            if weak:
                parts.append(tr("{n} unsure", n=weak))
            if missing:
                parts.append(tr("{n} not found", n=missing))
            hint = tr(" — check the songs marked ? (right-click → Pick another version)") if weak or missing else ""
            self.toast.emit(tr("Matching done: {result}", result=", ".join(parts)) + hint)

        self.worker.run(job, done, lambda e: self.toast.emit(tr("Matching failed: {error}", error=e)))

    @Slot("QVariantMap")
    def matchCandidates(self, track):
        """Every YouTube Music candidate for a track, scored (for the "Pilih versi lain…" picker)."""
        track = dict(track)
        uri = track.get("uri", "")

        def job():
            current = (self.resolver.cached(uri) or {}).get("v") if self.resolver else None
            out = []
            for c in (self.resolver.candidates(track, thorough=True) if self.resolver else [])[:12]:
                m = c.pop("match")
                out.append({**c, "score": m["score"], "tags": m["tags"], "current": c["id"] == current,
                            "deltaMs": (c.get("durationMs") or 0) - (track.get("durationMs") or 0)
                            if c.get("durationMs") and track.get("durationMs") else None})
            return out

        self.worker.run(job, lambda cands: self.matchCandidatesReady.emit(uri, cands),
                        lambda e: self.matchCandidatesReady.emit(uri, []))

    @Slot("QVariantMap", "QVariantMap")
    def chooseMatch(self, track, cand):
        """Use this YouTube Music upload for the track from now on."""
        if self.resolver is None:
            return
        track, cand = dict(track), dict(cand)
        info = self.resolver.choose(track, cand)
        patch = self._patch_from(info)
        self._store_patches({track["uri"]: patch})
        if self.player is not None:
            self.player.replaceMatch(track["uri"], patch)
        self.toast.emit(tr("Using “{name}” for this song", name=cand.get("name", "")))

    @Slot("QVariantMap")
    def saveAsPlaylist(self, info):
        """Keep a page made for today (a Daily Mix) as an own playlist, named with its date."""
        info = dict(info)
        tracks = [dict(t) for t in info.get("tracks") or []]
        if not tracks:
            self.toast.emit(tr("No songs to save"))
            return
        name = " • ".join(x for x in (info.get("name") or tr("Playlist"), info.get("date", "")) if x)
        pid = self.store.create_playlist(name, tracks, description=info.get("subtitle", ""))
        self._refresh_playlists()
        self.toast.emit(tr("Saved as “{name}”", name=name))
        self.playlistCreated.emit(pid)

    @Slot(str)
    def importLink(self, link):
        """Copy a public playlist or album from another service (imports.py) or YouTube Music into an
        own playlist, or add its new songs to the one imported from it before."""
        link = (link or "").strip()
        service = imports.service_for(link)
        yt = None if service else _yt_link(link, list_first=True)
        if service:
            self.toast.emit(tr("Reading the {service} playlist…", service=service.NAME))

            def fetch():
                kind, page = imports.read(link)
                if kind == "track":
                    raise imports.ImportFailed(tr("This is a link to one song: paste a link to a playlist or album."))
                return page
        elif yt and yt[0] in ("playlist", "album"):
            self.toast.emit(tr("Reading the YouTube Music playlist…"))
            fetch = lambda: youtube_collection(*yt)  # noqa: E731
        else:
            self.toast.emit(tr("Paste a link to a playlist or album from Spotify, Apple Music, Deezer, TIDAL, SoundCloud or YouTube Music"))
            return
        self.worker.run(fetch, self._import_page, lambda e: self.toast.emit(str(e)))

    @Slot(str, str, str)
    def exportM3u(self, context_uri, file_url, name=""):
        tracks = self.catalog.tracks_for(context_uri)
        if not tracks:
            self.toast.emit(tr("No songs to export"))
            return
        if not name and context_uri.startswith("senada:playlist:"):
            pl = self.store.playlist(context_uri.split(":", 2)[2])
            name = (pl or {}).get("name", "")
        self.exportTracksM3u(name or tr("Playlist"), tracks, file_url)

    @Slot(str, "QVariantList", str)
    def exportTracksM3u(self, name, tracks, file_url):
        path_str = QUrl(file_url).toLocalFile() if str(file_url).startswith("file:") else str(file_url)
        if not path_str:
            return
        path = Path(path_str)
        if not path.suffix:
            path = path.with_suffix(".m3u8")
        tracks_list = [dict(t) for t in (tracks or []) if isinstance(t, dict)]
        if not tracks_list:
            self.toast.emit(tr("No songs to export"))
            return

        def path_lookup(uri: str) -> str | None:
            if uri.startswith("local:file:"):
                return localfiles.path_of(uri)
            dl = getattr(self.catalog, "downloads", None)
            return dl.path_for(uri) if dl is not None else None

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(format_m3u(name or path.stem, tracks_list, path_lookup=path_lookup), encoding="utf-8")
            self.toast.emit(tr("Exported playlist to “{name}”", name=path.name))
        except OSError as e:
            self.toast.emit(tr("Could not export playlist: {error}", error=e))

    @Slot(str)
    def importM3u(self, file_url):
        path_str = QUrl(file_url).toLocalFile() if str(file_url).startswith("file:") else str(file_url)
        if not path_str:
            return
        path = Path(path_str)
        if not path.is_file():
            self.toast.emit(tr("File not found"))
            return

        def load_m3u():
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            title, entries = parse_m3u(text)
            tracks = []
            for entry in entries:
                if entry["type"] == "path":
                    loc = Path(entry["path"])
                    if not loc.is_absolute():
                        loc = path.parent / loc
                    if loc.is_file():
                        t = localfiles.read_track(loc)
                        if entry.get("name") and not t.get("name"):
                            t["name"] = entry["name"]
                        tracks.append(t)
                        continue
                elif entry["type"] == "yt":
                    try:
                        t = ytmusic.track(entry["id"])
                        if t:
                            tracks.append(t)
                            continue
                    except ytmusic.YTMusicError:
                        pass
                    if entry.get("name"):
                        tracks.append({
                            "uri": entry["uri"], "id": entry["id"], "name": entry["name"],
                            "artists": entry.get("artists") or tr("Unknown artist"),
                            "album": "", "durationMs": entry.get("durationMs", 0),
                            "explicit": False, "imageSmall": "", "image": "", "imageLarge": "",
                        })
                        continue
                query = f"{entry.get('artists', '')} {entry.get('name', '')}".strip()
                if query:
                    try:
                        hits = ytmusic.search(query).get("tracks") or []
                        if hits:
                            tracks.append(hits[0])
                    except ytmusic.YTMusicError:
                        pass
            return {"name": title or path.stem, "tracks": tracks}

        def on_done(res):
            tracks = res["tracks"]
            if not tracks:
                self.toast.emit(tr("No songs found in this M3U file"))
                return
            pid = self.store.create_playlist(res["name"], tracks)
            self._refresh_playlists()
            self.toast.emit(trn("{n} song imported into “{name}”", "{n} songs imported into “{name}”",
                                len(tracks), name=res["name"]))
            self.playlistCreated.emit(pid)

        self.toast.emit(tr("Reading M3U playlist…"))
        self.worker.run(load_m3u, on_done, lambda e: self.toast.emit(str(e)))
