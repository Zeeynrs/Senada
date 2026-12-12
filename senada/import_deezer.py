"""Public Deezer playlists, albums and songs, read from Deezer's own public API (api.deezer.com,
no account or key needed). A playlist comes page by page, all of it."""

import re

from . import import_common as common
from .i18n import tr

NAME = "Deezer"
PREFIX = "dz"         # collection ids: dz-<id>
SCHEME = "deezer"     # song uris: deezer:track:<id>
HOST_RE = re.compile(r"(?:^|[/.])(?:deezer\.com|deezer\.page\.link)(?:[/:?#]|$)", re.I)
LINK_RE = re.compile(r"deezer\.com/(?:[a-z]{2}(?:-[a-z]{2})?/)?(playlist|album|track)/(\d+)", re.I)
SHORT_RE = re.compile(r"(?:link\.deezer\.com|deezer\.page\.link)/\S+", re.I)
API = "https://api.deezer.com"
NOT_FOUND = 800  # Deezer's error code for "no data"


def parse_link(text: str) -> tuple[str, str] | None:
    m = LINK_RE.search(text or "")
    return (m.group(1).lower(), m.group(2)) if m else None


def track_url(tid: str) -> str:
    return f"https://www.deezer.com/track/{tid}"


def _api(url: str) -> dict:
    data = common.get_json(url if url.startswith("http") else API + url, NAME)
    error = data.get("error") if isinstance(data, dict) else None
    if error:
        if not isinstance(error, dict):
            error = {"message": str(error)}
        if error.get("code") == NOT_FOUND:
            raise common.ImportFailed(tr("{service} could not find this link (make sure it is public).", service=NAME))
        raise common.ImportFailed(tr("{service} refused the request: {error}", service=NAME, error=error.get("message", "")))
    return data if isinstance(data, dict) else {}


def _covers(obj: dict, key: str) -> tuple:
    return obj.get(f"{key}_medium") or "", obj.get(f"{key}_big") or "", obj.get(f"{key}_xl") or ""


def _track(t: dict, album: str = "", covers: tuple | None = None) -> dict:
    album_info = t.get("album") or {}
    return common.track(
        f"deezer:track:{t['id']}", t.get("title") or t.get("title_short") or "", (t.get("artist") or {}).get("name", ""),
        album_info.get("title") or album, (t.get("duration") or 0) * 1000, t.get("explicit_lyrics"),
        covers or _covers(album_info, "cover"), playable=t.get("readable", True) is not False)


def _all(first: dict) -> list[dict]:
    """The items of a list and of the pages after it."""
    items, url = list(first.get("data") or []), first.get("next")
    while url and len(items) < common.MAX_TRACKS:
        page = _api(url)
        items += page.get("data") or []
        url = page.get("next")
    return items


def fetch(kind: str, sid: str) -> dict:
    if kind == "track":
        t = _api(f"/track/{sid}")
        artist = (t.get("artist") or {}).get("name", "")
        return common.collection(NAME, PREFIX, kind, sid, t.get("title") or NAME, artist, [_track(t)], track_url(sid),
                                 _covers(t.get("album") or {}, "cover"))
    data = _api(f"/{kind}/{sid}")
    listed = _all(data.get("tracks") or {})
    total = data.get("nb_tracks") or 0
    # a long playlist lists only its first songs (and no next page): read on from there
    while kind == "playlist" and len(listed) < min(total, common.MAX_TRACKS):
        more = _api(f"/playlist/{sid}/tracks?index={len(listed)}&limit=100").get("data") or []
        if not more:
            break
        listed += more
    items = [t for t in listed if isinstance(t, dict) and t.get("id") and t.get("type", "track") == "track"]
    if kind == "album":
        covers = _covers(data, "cover")
        tracks = [_track(t, data.get("title", ""), covers) for t in items]
        subtitle = (data.get("artist") or {}).get("name", "")
    else:
        covers = _covers(data, "picture")
        tracks = [_track(t) for t in items]
        subtitle = (data.get("creator") or {}).get("name", "")
    return common.collection(NAME, PREFIX, kind, sid, data.get("title") or NAME, subtitle, tracks,
                             f"https://www.deezer.com/{kind}/{sid}", covers, data.get("description") or "",
                             complete=len(listed) >= total)
