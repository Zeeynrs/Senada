"""Web links to the song that is playing, for other apps (MPRIS, Discord)."""

from . import imports


def track_link(state) -> str:
    uri = state.get("uri", "") or ""
    if uri.startswith("yt:track:"):
        return "https://music.youtube.com/watch?v=" + uri.split(":", 2)[2]
    # a song imported from another service: the address kept with it, or made from its uri
    return state.get("url") or imports.track_link(uri)
