"""Public SoundCloud sets (playlists and albums) and songs, read without a SoundCloud account.

SoundCloud's web player reads its own API (api-v2.soundcloud.com) with a client id written in
its scripts; the same id is taken from there (as yt-dlp does), kept in the cache and looked up
again when SoundCloud changes it. A set lists only its first songs in full and the rest by id;
those are read in batches. Many songs on SoundCloud are not on YouTube Music: such a song gets
the "pick a version" mark like any import without a good match.
"""

import re
import urllib.parse

from . import import_common as common
from .config import CACHE_DIR, read_json, write_private
from .i18n import tr

NAME = "SoundCloud"
PREFIX = "sc"           # collection ids: sc-<id>
SCHEME = "soundcloud"   # song uris: soundcloud:track:<id>
HOST_RE = re.compile(r"(?:^|[/.])(?:soundcloud\.com|snd\.sc)(?:[/:?#]|$)", re.I)
# a private ("secret") link ends in its secret: /s-AbC123
SET_RE = re.compile(r"(?<![\w.-])(?:(?:www|m)\.)?soundcloud\.com/([\w-]+)/sets/([\w-]+)(/s-\w+)?", re.I)
TRACK_RE = re.compile(r"(?<![\w.-])(?:(?:www|m)\.)?soundcloud\.com/([\w-]+)/([\w-]+)(/s-\w+)?/?(?:[?#]|$|\s)", re.I)
SHORT_RE = re.compile(r"(?:on\.soundcloud\.com|snd\.sc)/\S+", re.I)
# first parts of soundcloud.com addresses that are pages of the site, not users
NOT_USERS = {"discover", "search", "stream", "you", "upload", "charts", "stations", "people", "pages", "terms-of-use",
             "settings", "messages", "notifications", "jobs", "imprint", "mobile", "tags", "feed", "pro", "for", "go",
             "artists", "creators", "popular", "connect", "signin", "logout", "explore"}
# second parts that are a user's pages, not a song
USER_PAGES = {"sets", "likes", "tracks", "albums", "reposts", "followers", "following", "popular-tracks", "spotlight",
              "comments", "playlists", "toptracks"}
API = "https://api-v2.soundcloud.com"
CLIENT_CACHE = CACHE_DIR / "soundcloud.json"
BATCH = 50   # songs read by id at once


def parse_link(text: str) -> tuple[str, str] | None:
    m = SET_RE.search(text or "")
    if m:
        return ("playlist", f"{m.group(1)}/sets/{m.group(2)}{m.group(3) or ''}") \
            if m.group(1).lower() not in NOT_USERS else None
    m = TRACK_RE.search(text or "")
    if m and m.group(1).lower() not in NOT_USERS and m.group(2).lower() not in USER_PAGES:
        return "track", f"{m.group(1)}/{m.group(2)}{m.group(3) or ''}"
    return None


def track_url(tid: str) -> str:
    return ""   # a song's address is its user's and title's: kept with the song instead ("url")


def _client_id(refresh: bool = False) -> str:
    """The web player's client id: cached, or read from its scripts."""
    if not refresh:
        cached = read_json(CLIENT_CACHE).get("client_id")
        if isinstance(cached, str) and re.fullmatch(r"[A-Za-z0-9]{32}", cached):
            return cached
    home = common.get_text("https://soundcloud.com/", NAME)
    for script in reversed(re.findall(r'<script[^>]+src="(https://a-v2\.sndcdn\.com/assets/[^"]+\.js)"', home)):
        try:
            m = re.search(r'client_id\s*[:=]\s*"([A-Za-z0-9]{32})"', common.get_text(script, NAME))
        except common.ImportFailed:
            continue
        if m:
            write_private(CLIENT_CACHE, {"client_id": m.group(1)})
            return m.group(1)
    raise common.ImportFailed(tr("The {service} page format changed; the import cannot be read yet.", service=NAME))


def _api(path: str, query: dict):
    """A call to SoundCloud's API, once more with a new client id if the cached one is refused."""
    for refresh in (False, True):
        url = f"{API}{path}?{urllib.parse.urlencode({**query, 'client_id': _client_id(refresh=refresh)})}"
        try:
            return common.get_json(url, NAME)
        except common.ImportFailed as e:
            if refresh or e.code not in (401, 403):
                raise
    return None


def _covers(url: str) -> tuple:
    if not url:
        return "", "", ""
    return url, url.replace("-large.", "-t300x300."), url.replace("-large.", "-t500x500.")


def _track(t: dict) -> dict:
    title = t.get("title") or ""
    artist = ((t.get("publisher_metadata") or {}).get("artist") or "").strip()
    if not artist:   # uploads are often named "Artist - Title"
        head, sep, rest = title.partition(" - ")
        artist, title = (head.strip(), rest.strip()) if sep and head.strip() and rest.strip() \
            else ((t.get("user") or {}).get("username", ""), title)
    art = t.get("artwork_url") or (t.get("user") or {}).get("avatar_url") or ""
    return common.track(f"soundcloud:track:{t['id']}", title, artist, "", t.get("duration") or 0, False, _covers(art),
                        playable=t.get("streamable", True) is not False, url=t.get("permalink_url") or "")


def _full(tracks: list[dict]) -> list[dict]:
    """The set's songs, those listed only by id read in batches."""
    missing = [str(t["id"]) for t in tracks if t.get("id") and not t.get("title")]
    found = {}
    for i in range(0, len(missing), BATCH):
        found_now = _api("/tracks", {"ids": ",".join(missing[i:i + BATCH])})
        for t in found_now if isinstance(found_now, list) else []:
            if isinstance(t, dict) and t.get("id"):
                found[t["id"]] = t
    return [found.get(t.get("id"), t) for t in tracks if isinstance(t, dict) and t.get("id")]


def fetch(kind: str, sid: str) -> dict:
    if sid.isdigit():   # opened again from the library: by its id
        data = _api(f"/{'tracks' if kind == 'track' else 'playlists'}/{sid}", {})
    else:
        data = _api("/resolve", {"url": f"https://soundcloud.com/{sid}"})
    if not isinstance(data, dict) or data.get("kind") not in ("playlist", "track"):
        raise common.ImportFailed(tr("{service} could not find this link (make sure it is public).", service=NAME))
    if data["kind"] == "track":
        t = _track(data)
        return common.collection(NAME, PREFIX, "track", str(data["id"]), t["name"], t["artists"], [t],
                                 data.get("permalink_url", ""), (t["imageSmall"], t["image"], t["imageLarge"]))
    tracks = [_track(t) for t in _full(data.get("tracks") or [])[:common.MAX_TRACKS] if t.get("title")]
    kind = "album" if data.get("set_type") in ("album", "ep", "single", "compilation") else "playlist"
    return common.collection(NAME, PREFIX, kind, str(data["id"]), data.get("title") or NAME,
                             (data.get("user") or {}).get("username", ""), tracks, data.get("permalink_url", ""),
                             _covers(data.get("artwork_url") or ""), data.get("description") or "")
