"""Favorite parts: the stretch of a song you love most (a chorus, a drop, a solo).

A song (by its uri, so a YouTube Music, offline or local file song alike) keeps up to
MAX_PARTS parts of at least MIN_PART_MS each, as {"startMs", "endMs"}, in order and apart:
a new part that overlaps one (or comes within MERGE_GAP_MS of it) is joined with it. They are
stored with the library (store.py) and go into backups (backup.py). The player can play one
part on its own, or only the parts of a list of songs, one after the other (Player.partMode).
"""

MAX_PARTS = 3
MIN_PART_MS = 5000
MERGE_GAP_MS = 1000   # parts closer than this become one
LEAD_IN_MS = 400      # a part marked from the lyrics starts this much before its first line
TAIL_MS = 1500        # after the last line's sung end, for the last word to ring out
LAST_LINE_MS = 6000   # how long the last line of the lyrics is taken to last when nothing says


def _part(item) -> dict | None:
    """{"startMs", "endMs"} as whole milliseconds, or None for anything that is not a part."""
    if not isinstance(item, dict):
        return None
    try:
        start, end = int(item.get("startMs")), int(item.get("endMs"))
    except (TypeError, ValueError):
        return None
    start = max(0, start)
    return {"startMs": start, "endMs": end} if end > start else None


def _merged(items: list[dict]) -> list[dict]:
    """The parts in order, the ones that overlap or nearly touch joined into one."""
    out = []
    for p in sorted(items, key=lambda p: p["startMs"]):
        if out and p["startMs"] <= out[-1]["endMs"] + MERGE_GAP_MS:
            out[-1]["endMs"] = max(out[-1]["endMs"], p["endMs"])
        else:
            out.append(dict(p))
    return out


def clean(items, duration_ms: int = 0) -> list[dict]:
    """The valid parts of `items`, in order: overlapping ones joined, too short ones dropped,
    at most MAX_PARTS (the first ones). With the song's length known, no part runs past it."""
    found = [p for p in map(_part, items if isinstance(items, list) else []) if p]
    if duration_ms and duration_ms > 0:
        found = [{**p, "endMs": min(p["endMs"], int(duration_ms))} for p in found if p["startMs"] < duration_ms]
    return [p for p in _merged(found) if p["endMs"] - p["startMs"] >= MIN_PART_MS][:MAX_PARTS]


def clean_all(data) -> dict:
    """{uri: parts} with every song's parts cleaned; songs left without any are dropped."""
    if not isinstance(data, dict):
        return {}
    out = {}
    for uri, items in data.items():
        found = clean(items)
        if isinstance(uri, str) and uri and found:
            out[uri] = found
    return out


def add(items: list[dict], start_ms: int, end_ms: int, duration_ms: int = 0) -> tuple[list[dict], str]:
    """The song's parts with a new one, and what became of it: "added", "merged" (it overlapped
    a part and the two are one now), "short" (under MIN_PART_MS) or "full" (MAX_PARTS already).
    Rejected, the parts come back as they were."""
    have = clean(items, duration_ms)
    start, end = sorted((int(start_ms), int(end_ms)))
    start = max(0, start)
    if duration_ms and duration_ms > 0:
        end = min(end, int(duration_ms))
    if end - start < MIN_PART_MS:
        return have, "short"
    new = {"startMs": start, "endMs": end}
    joined = _merged(have + [new])
    if len(joined) > MAX_PARTS:
        return have, "full"
    return joined, "added" if len(joined) > len(have) else "merged"


def remove(items: list[dict], index: int) -> list[dict]:
    have = clean(items)
    return [p for i, p in enumerate(have) if i != index]


def index_at(items: list[dict], pos_ms: int) -> int:
    """The part that `pos_ms` is in (-1: none)."""
    return next((i for i, p in enumerate(items or []) if p["startMs"] <= pos_ms < p["endMs"]), -1)


def from_lyrics(lines: list, first: int, last: int, offset_ms: int = 0, duration_ms: int = 0) -> tuple[int, int] | None:
    """(start, end) in the song for the synced lyric lines `first` to `last`: from just before
    the first one is sung to where the line after the last one starts (or, for the last line of
    the lyrics, a little after it is sung). `offset_ms` is the lyrics' own timing correction
    (Lyrics.offset): a line shows at song position t - offset. A single short line still makes a
    part of MIN_PART_MS. None without timed lines."""
    lines = [l for l in lines or [] if isinstance(l, dict)]
    first, last = sorted((int(first), int(last)))
    if not lines or first < 0 or last >= len(lines):
        return None
    try:
        begin = int(lines[first]["t"])
        if last + 1 < len(lines):
            end = int(lines[last + 1]["t"])
        else:
            sung = int(lines[last].get("end") or 0)
            end = sung + TAIL_MS if sung > int(lines[last]["t"]) else int(lines[last]["t"]) + LAST_LINE_MS
    except (KeyError, TypeError, ValueError):
        return None
    start = max(0, begin - int(offset_ms) - LEAD_IN_MS)
    end = max(end - int(offset_ms), start + MIN_PART_MS)
    if duration_ms and duration_ms > 0:
        end = min(end, int(duration_ms))
    return (start, end) if end > start else None
