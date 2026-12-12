"""Importing public playlists, albums and songs from other music services, by link.

Each service has a module with the same parts:
  NAME        the service's name, as shown
  PREFIX      collection ids of its pages: "<prefix>-<id>"
  SCHEME      uris of its songs: "<scheme>:track:<id>"
  HOST_RE     its addresses (also short links), to tell a link is meant for it
  SHORT_RE    its short links, which lead to a full link (optional)
  identity(kind, id) -> str   the same for ids that stand for the same thing (optional)
  parse_link(text) -> (kind, id) | None   kind: "playlist", "album" or "track"
  fetch(kind, id) -> page                  a collection page (import_common.collection)
  track_url(id) -> str                     a song's address on the service ("" if unknown)

Imported songs keep only what the service says about them; the resolver finds their audio on
YouTube Music (resolver.py), as for Spotify, the first service imported this way.
"""

import http.client
import re

from . import import_apple, import_common, import_deezer, import_soundcloud, import_tidal, spotify_import
from .i18n import tr

SERVICES = (spotify_import, import_apple, import_deezer, import_tidal, import_soundcloud)
NAMES = ", ".join(s.NAME for s in SERVICES)
TRACK_PREFIXES = tuple(f"{s.SCHEME}:track:" for s in SERVICES)
SCHEMES = tuple(f"{s.SCHEME}:" for s in SERVICES)
ImportFailed = import_common.ImportFailed
# text that starts with a link (not a search that names a site somewhere)
LINK_START = re.compile(r"^\s*(?:https?://|[\w-]+(?:\.[\w-]+)+/|(?:spotify|apple|deezer|tidal|soundcloud):)", re.I)


def is_link(text: str) -> bool:
    return bool(LINK_START.match(text or ""))


def is_short(text: str) -> bool:
    """A short link of a service (it leads to the real one)."""
    service = service_for(text)
    short = getattr(service, "SHORT_RE", None) if service else None
    return bool(short and short.search(text))


def fetch(service, kind: str, sid: str) -> dict:
    """service.fetch, with an answer of a shape the service never gave reported as unreadable."""
    try:
        return service.fetch(kind, sid)
    except ImportFailed:
        raise
    except (AttributeError, TypeError, KeyError, IndexError, ValueError, http.client.HTTPException) as e:
        raise ImportFailed(tr("The {service} data cannot be read.", service=service.NAME)) from e


def service_for(text: str):
    """The service a link is meant for (also a short link or one that cannot be imported)."""
    return next((s for s in SERVICES if s.HOST_RE.search(text or "")), None)


def parse(text: str):
    """(service, kind, id) for a link to something that can be imported, else None."""
    for service in SERVICES:
        found = service.parse_link(text)
        if found:
            return (service, *found)
    return None


def read(text: str) -> tuple[str, dict]:
    """(kind, page) for a link; blocking (network). Short links are followed first."""
    found = parse(text)
    if not found:
        service = service_for(text)
        short = getattr(service, "SHORT_RE", None) if service else None
        match = short.search(text) if short else None
        if match:
            found = parse(import_common.final_url(match.group(0), service.NAME))
    if not found:
        raise ImportFailed(tr("This link is not a playlist, album or song that can be imported."))
    service, kind, sid = found
    return kind, fetch(service, kind, sid)


def from_collection_id(cid: str):
    """(service, id) for the id of an imported page ("dz-123"), else None."""
    for service in SERVICES:
        if (cid or "").startswith(f"{service.PREFIX}-"):
            return service, cid[len(service.PREFIX) + 1:]
    return None


def is_imported(uri: str) -> bool:
    """A song imported from another service (played through its YouTube Music match)."""
    return (uri or "").startswith(TRACK_PREFIXES)


def _service_of(uri: str):
    return next((s for s in SERVICES if (uri or "").startswith(f"{s.SCHEME}:track:")), None)


def service_name(uri: str) -> str:
    service = _service_of(uri)
    return service.NAME if service else ""


def track_link(uri: str) -> str:
    """The song's address on the service it was imported from ("" if none)."""
    service = _service_of(uri)
    return service.track_url(uri.rsplit(":", 1)[-1]) if service else ""
