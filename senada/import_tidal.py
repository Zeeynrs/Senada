"""Public TIDAL playlists, albums and songs, read without a TIDAL account.

TIDAL's API needs a login, but its embed player (embed.tidal.com, made to show a playlist on
other sites) carries the songs as data: title, artists, album and cover, not their length.
The name comes from the playlist's own page on tidal.com.
"""

import html as htmllib
import json
import re

from . import import_common as common
from .i18n import tr

NAME = "TIDAL"
PREFIX = "td"         # collection ids: td-<id>
SCHEME = "tidal"      # song uris: tidal:track:<id>
HOST_RE = re.compile(r"(?:^|[/.])(?:tidal\.com|tidal\.link)(?:[/:?#]|$)", re.I)
LINK_RE = re.compile(r"tidal\.com/(?:browse/)?(?:[a-z]{2}/)?(playlist|album|track)/"
                     r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\d+)", re.I)
SHORT_RE = re.compile(r"tidal\.link/\S+", re.I)
META_RE = re.compile(r"window\.tidalMediaSessionMetadata\s*=\s*")


def parse_link(text: str) -> tuple[str, str] | None:
    m = LINK_RE.search(text or "")
    return (m.group(1).lower(), m.group(2).lower()) if m else None


def track_url(tid: str) -> str:
    return f"https://tidal.com/browse/track/{tid}"


def _covers(artwork: list) -> tuple:
    by_size = {}
    for a in artwork if isinstance(artwork, list) else []:
        if not isinstance(a, dict):
            continue
        try:
            by_size[int(str(a.get("sizes", "0")).split("x")[0])] = a.get("src", "")
        except ValueError:
            continue
    if not by_size:
        return "", "", ""
    sizes = sorted(by_size)
    pick = lambda want: by_size[min(sizes, key=lambda s: abs(s - want))]  # noqa: E731
    return pick(160), pick(320), by_size[sizes[-1]]


def _title(kind: str, sid: str) -> str:
    """The playlist's or album's name, from its page (the embed player does not say)."""
    try:
        page = common.get_text(f"https://tidal.com/browse/{kind}/{sid}", NAME)
    except common.ImportFailed:
        return ""
    m = re.search(r"<title>([^<]*)</title>", page)
    title = htmllib.unescape(m.group(1)).strip() if m else ""
    title = re.sub(r"\s+(?:by\s.+\s)?on TIDAL$", "", title)   # "Achtung Baby by U2 on TIDAL"
    return "" if title.upper().startswith("TIDAL") else title


def fetch(kind: str, sid: str) -> dict:
    embed = common.get_text(f"https://embed.tidal.com/{kind}s/{sid}", NAME)
    m = META_RE.search(embed)
    try:   # the object as JSON, wherever it ends (more script may follow on its line)
        songs = json.JSONDecoder().raw_decode(embed, m.end())[0] if m else {}
    except ValueError:
        songs = {}
    if not isinstance(songs, dict):
        songs = {}
    tracks = [common.track(f"tidal:track:{tid}", s.get("title", ""), s.get("artist", ""), s.get("album", ""),
                           covers=_covers(s.get("artwork"))) for tid, s in songs.items() if isinstance(s, dict)]
    if not tracks:
        raise common.ImportFailed(tr("{service} could not find this link (make sure it is public).", service=NAME))
    if kind == "track":
        name, subtitle = tracks[0]["name"], tracks[0]["artists"]
    else:
        name = _title(kind, sid) or (tracks[0]["album"] if kind == "album" else "")
        subtitle = tracks[0]["artists"] if kind == "album" else ""
    return common.collection(NAME, PREFIX, kind, sid, name, subtitle, tracks, f"https://tidal.com/browse/{kind}/{sid}")
