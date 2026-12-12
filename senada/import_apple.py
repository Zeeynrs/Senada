"""Public Apple Music playlists, albums and songs, read without an Apple account.

Albums and songs come from Apple's public iTunes lookup API (itunes.apple.com/lookup). A
playlist has no such API: its page on music.apple.com carries its songs as data (the first
100 or so of a long playlist). Ids keep the storefront (country) the link was for: "us_<id>".
"""

import json
import re
import urllib.parse

from . import import_common as common
from .i18n import tr

NAME = "Apple Music"
PREFIX = "am"         # collection ids: am-<storefront>_<id>
SCHEME = "apple"      # song uris: apple:track:<id>
HOST_RE = re.compile(r"(?:^|[/.])(?:music|itunes|geo\.music)\.apple\.com(?:[/:?#]|$)", re.I)
LINK_RE = re.compile(r"(?:music|itunes|geo\.music)\.apple\.com/(?:([a-z]{2})/)?(playlist|album|song)/(?:[^/?#\s]+/)?"
                     r"(?:id)?(pl\.[\w-]+|\d+)(?:[^\s#]*?[?&]i=(\d+))?", re.I)
LOOKUP = "https://itunes.apple.com/lookup"
DATA_RE = re.compile(r'<script type="application/json" id="serialized-server-data">(.*?)</script>', re.S)
SIZES = ("300x300", "600x600", "1200x1200")


def parse_link(text: str) -> tuple[str, str] | None:
    m = LINK_RE.search(text or "")
    if not m:
        return None
    country, kind, item, song = (m.group(1) or "us").lower(), m.group(2).lower(), m.group(3), m.group(4)
    if song:   # a song shared from its album
        return "track", f"{country}_{song}"
    return ("track" if kind == "song" else kind), f"{country}_{item}"


def identity(kind: str, sid: str) -> str:
    """The same for every country's link to one album or to one playlist somebody made. Apple's own
    playlists (pl.<hex>) keep their country: "Today's Hits" has other songs in each one."""
    item = _split(sid)[1]
    return sid if kind == "playlist" and not item.startswith("pl.u-") else item


def track_url(tid: str) -> str:
    return f"https://music.apple.com/song/{tid}"


def _split(sid: str) -> tuple[str, str]:
    country, _, item = sid.partition("_")
    return (country, item) if item else ("us", country)


def _lookup_covers(url100: str) -> tuple:
    return tuple(url100.replace("100x100", size) for size in SIZES) if url100 else ("", "", "")


def _template_covers(artwork: dict) -> tuple:
    url = ((artwork or {}).get("dictionary") or {}).get("url") or ""
    if not url:
        return "", "", ""
    url = url.replace("{c}", "bb").replace("{f}", "jpg")
    return tuple(url.replace("{w}x{h}", size) for size in SIZES)


def _lookup(country: str, item: str, kind: str) -> dict:
    query = {"id": item, "country": country}
    if kind == "album":
        query.update(entity="song", limit=200)
    data = common.get_json(f"{LOOKUP}?{urllib.parse.urlencode(query)}", NAME)
    results = [r for r in ((data if isinstance(data, dict) else {}).get("results") or []) if isinstance(r, dict)]
    songs = [r for r in results if r.get("wrapperType") == "track" and r.get("kind") == "song"]
    if not songs:
        raise common.ImportFailed(tr("{service} could not find this link (make sure it is public).", service=NAME))
    tracks = [common.track(f"apple:track:{s['trackId']}", s.get("trackName", ""), s.get("artistName", ""),
                           s.get("collectionName", ""), s.get("trackTimeMillis") or 0,
                           s.get("trackExplicitness") == "explicit", _lookup_covers(s.get("artworkUrl100", "")))
              for s in songs]
    head = results[0] if kind == "album" else songs[0]
    name = head.get("collectionName", "") if kind == "album" else head.get("trackName", "")
    source = head.get("collectionViewUrl" if kind == "album" else "trackViewUrl") or \
        f"https://music.apple.com/{country}/{'album' if kind == 'album' else 'song'}/{item}"
    return common.collection(NAME, PREFIX, kind, f"{country}_{item}", name, head.get("artistName", ""), tracks, source,
                             _lookup_covers(head.get("artworkUrl100", "")))


def _items(data, kind: str) -> list[dict]:
    """Every item of that kind ("song", "playlist") on the page, in order."""
    out, todo = [], [data]
    while todo:
        node = todo.pop()
        if isinstance(node, dict):
            descriptor = node.get("contentDescriptor")
            if isinstance(descriptor, dict) and descriptor.get("kind") == kind and node.get("title"):
                out.append(node)
            todo.extend(reversed(list(node.values())))
        elif isinstance(node, list):
            todo.extend(reversed(node))
    return out


def _playlist(country: str, item: str) -> dict:
    url = f"https://music.apple.com/{country}/playlist/{item}"
    html = common.get_text(url, NAME)
    m = DATA_RE.search(html)
    try:
        data = json.loads(m.group(1)) if m else None
    except ValueError:
        data = None
    if data is None:
        raise common.ImportFailed(tr("The {service} page format changed; the import cannot be read yet.", service=NAME))
    tracks = []
    for s in _items(data, "song"):
        sid = ((s.get("contentDescriptor") or {}).get("identifiers") or {}).get("storeAdamID") or s.get("id")
        if not sid:
            continue
        album = next((link.get("title", "") for link in s.get("tertiaryLinks") or []), "")
        tracks.append(common.track(f"apple:track:{sid}", s.get("title", ""), s.get("artistName", ""), album,
                                   s.get("duration") or 0, s.get("showExplicitBadge"), _template_covers(s.get("artwork"))))
    head = next(iter(_items(data, "playlist")), {})
    curator = next((link.get("title", "") for link in head.get("subtitleLinks") or []), "")
    # "Playlist · 250 Songs": a long playlist shows only its first songs on the page
    total = re.search(r'<meta (?:name|property)="og:description" content="[^"]*?·\s*(\d[\d.,]*)[^"·]*"', html)
    total = int(re.sub(r"\D", "", total.group(1))) if total else 0
    tracks = common._dedupe(tracks)
    return common.collection(NAME, PREFIX, "playlist", f"{country}_{item}", head.get("title", ""), curator, tracks, url,
                             _template_covers(head.get("artwork")), complete=not total or len(tracks) >= total)


def fetch(kind: str, sid: str) -> dict:
    country, item = _split(sid)
    if kind == "playlist":
        return _playlist(country, item)
    return _lookup(country, item, kind)
