"""What the importers of other music services share (see imports.py): reading their public
pages and APIs, the errors shown when that fails, and the shape of an imported song and
collection, the same as a Spotify import's (spotify_import.py).

An imported song carries only what the service says about it (title, artists, album, length,
cover) and a uri of its own ("deezer:track:<id>", …); the resolver finds the matching audio on
YouTube Music when it is played.
"""

import http.client
import json
import urllib.error
import urllib.request

from . import net
from .i18n import tr, trn

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
MAX_TRACKS = 10_000  # songs read from one playlist at most


class ImportFailed(Exception):
    """A link could not be read; the message is shown to the user. `code`: the HTTP status, if any."""

    def __init__(self, message: str, code: int = 0):
        super().__init__(message)
        self.code = code


def _request(url: str, headers: dict | None):
    return urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})


def get_text(url: str, service: str, headers: dict | None = None, timeout: int = 15) -> str:
    try:
        with net.urlopen(_request(url, headers), timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            raise ImportFailed(tr("{service} could not find this link (make sure it is public).", service=service),
                               e.code) from e
        raise ImportFailed(tr("{service} refused the request (HTTP {code}).", service=service, code=e.code), e.code) from e
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as e:
        raise ImportFailed(tr("Could not reach {service}: {error}", service=service, error=getattr(e, "reason", e))) from e


def get_json(url: str, service: str, headers: dict | None = None, timeout: int = 15):
    text = get_text(url, service, headers, timeout)
    try:
        return json.loads(text)
    except ValueError as e:
        raise ImportFailed(tr("The {service} data cannot be read.", service=service)) from e


def final_url(url: str, service: str) -> str:
    """Where a short link (link.deezer.com/…, on.soundcloud.com/…) leads."""
    if "://" not in url:
        url = "https://" + url
    try:
        with net.urlopen(_request(url, None), timeout=15) as resp:
            return resp.geturl()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ImportFailed(tr("Could not reach {service}: {error}", service=service, error=getattr(e, "reason", e))) from e


def track(uri: str, name: str, artists: str, album: str = "", duration_ms: int = 0, explicit: bool = False,
          covers: tuple = ("", "", ""), playable: bool = True, url: str = "") -> dict:
    """An imported song. covers: (small, normal, large) art addresses; url: its address on the
    service, where its uri does not tell it (links.py)."""
    small, image, large = covers
    extra = {"url": url} if url else {}
    return {
        **extra,
        "uri": uri,
        "id": uri.rsplit(":", 1)[-1],
        "name": name or "",
        "artists": artists or "",
        "artistId": "",
        "album": album or "",
        "albumId": "",
        "imageSmall": small or image,
        "image": image or large or small,
        "imageLarge": large or image,
        "durationMs": int(duration_ms or 0),
        "explicit": bool(explicit),
        "playable": playable,
    }


def _dedupe(tracks: list[dict]) -> list[dict]:
    seen, out = set(), []
    for t in tracks:
        if t["uri"] not in seen:
            seen.add(t["uri"])
            out.append(t)
    return out


def collection(service: str, prefix: str, kind: str, sid: str, name: str, subtitle: str, tracks: list[dict],
               source: str, covers: tuple = ("", "", ""), description: str = "", complete: bool = True) -> dict:
    """A page of imported songs, in the shape the catalog pages have. kind: "playlist", "album"
    or "track" (a song link: a page of that one song). complete: False when only the first
    songs could be read."""
    tracks = _dedupe(tracks)
    if not any(covers):   # no art of its own: the first song's
        first = next((t for t in tracks if t.get("image")), None)
        covers = (first["imageSmall"], first["image"], first["imageLarge"]) if first else covers
    small, image, large = covers
    page_kind = "album" if kind == "album" else "playlist"
    cid = f"{prefix}-{sid}"
    if not tracks:
        note = tr("This playlist is empty or not public.")
    elif complete:
        note = trn("Read from {service}: {n} song.", "Read from {service}: {n} songs.", len(tracks), service=service)
    else:
        note = tr("Only the first {n} songs can be read from {service} right now.", n=len(tracks), service=service)
    if tracks:
        note += " " + tr("The audio is found on YouTube Music automatically.")
    return {
        "kind": page_kind,
        "id": cid,
        "uri": f"senada:{page_kind}:{cid}",
        "name": name or service,
        "typeLabel": tr("{service} album", service=service) if kind == "album" else tr("{service} playlist", service=service),
        "subtitle": subtitle or service,
        "description": description or "",
        "imageSmall": small or image,
        "image": image or large or small,
        "imageLarge": large or image,
        "tracks": tracks,
        "note": note,
        "source": source,
        "complete": complete,
    }
