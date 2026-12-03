# Portions adapted from Mochy Music (https://github.com/realidkroo/Mochy-Music, commit 3071023), GPL-3.0.
"""LyricsPlus lyrics source (https://lyricsplus.binimum.org, mirrored on lyricsplus.prjktla.my.id)
and shared helpers for HTTP mirrors and backing vocals.

Returns lyrics in senada/lyrics.py's format:
  {"synced": True, "lines": [{"t", "text", "words"?: [{"t", "d", "text"}], "voice"?, "bg"?, "trans"?}]}
"""

import bisect
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from . import net

ENDPOINTS = (
    "https://lyricsplus.binimum.org/v2/lyrics/get",
    "https://lyricsplus.prjktla.my.id/v2/lyrics/get",
)
HEADERS = {
    "Accept": "application/json",
    "User-Agent": "Senada/0.1 (desktop music player)",
}
GROUP_VOICE = "v1000"

_SPACES = re.compile(r"\s+")
_VIDEO_LABEL = r"official (?:audio|(?:music )?video)|(?:official )?lyric(?:s)? video"
_VIDEO_SUFFIX = re.compile(
    rf"\s*(?:\(\s*(?:{_VIDEO_LABEL})\s*\)|\[\s*(?:{_VIDEO_LABEL})\s*\]|\s[-–—]\s+(?:{_VIDEO_LABEL}))$",
    re.I,
)
_TOPIC_SUFFIX = re.compile(r"\s+[-–—]\s+Topic$", re.I)
_BACKING_BRACKETS = str.maketrans("", "", "()[]")

_LRC_LINE_TAG = re.compile(r"\[(\d+):([0-5]?\d)(?:[.:](\d+))?\]")
_LRC_WORD_TAG = re.compile(r"<(\d+):([0-5]?\d)(?:[.:](\d+))?>")
_LRC_META_TAG = re.compile(r"\[[a-zA-Z#]+:[^\]]*\]")
_LRC_OFFSET_TAG = re.compile(r"\[offset:\s*([+-]?\d+)\s*\]", re.I)
_LRC_AGENT_TAG = re.compile(r"\{agent:([^}]+)\}", re.I)
_LRC_BG_TAG = re.compile(r"^\s*\{bg\}\s*", re.I)


# ---- backing vocal text & bracket helpers --------------------------------------------

def strip_backing_brackets(text: str) -> str:
    """Remove parentheses/brackets from a backing vocal line and collapse whitespace."""
    return _SPACES.sub(" ", (text or "").translate(_BACKING_BRACKETS).strip())


def _trim_last_word(words: list[dict]) -> None:
    if not words:
        return
    last = words[-1]
    cleaned = last["text"].rstrip()
    if not cleaned:
        words.pop()
    elif cleaned != last["text"]:
        words[-1] = {**last, "text": cleaned}


def strip_backing_brackets_words(words: list[dict]) -> list[dict]:
    """Remove parentheses/brackets from timed backing vocal words while preserving spaces."""
    if not words:
        return []
    cleaned: list[dict] = []
    for word in words:
        bare = _SPACES.sub(" ", word["text"].translate(_BACKING_BRACKETS))
        if not bare.strip():
            if bare and cleaned and not cleaned[-1]["text"].endswith(" "):
                cleaned[-1] = {**cleaned[-1], "text": cleaned[-1]["text"] + " "}
            continue
        normalized = bare.lstrip() if not cleaned else bare
        cleaned.append(word if normalized == word["text"] else {**word, "text": normalized})
    _trim_last_word(cleaned)
    return cleaned


def _merge_background(existing: dict | None, added: dict) -> dict:
    if existing is None:
        return added
    ex_words = existing.get("words") or []
    add_words = added.get("words") or []
    if ex_words and add_words:
        left = list(ex_words)
        if not left[-1]["text"].endswith(" "):
            left[-1] = {**left[-1], "text": left[-1]["text"] + " "}
        merged_words = left + list(add_words)
    else:
        merged_words = list(ex_words) + list(add_words)
    ends = [v for v in (existing.get("end"), added.get("end")) if v is not None]
    out = {
        "t": min(existing["t"], added["t"]),
        "text": f"{existing['text']} {added['text']}".strip(),
    }
    if merged_words:
        out["words"] = merged_words
    if ends:
        out["end"] = max(ends)
    voice = existing.get("voice") or added.get("voice")
    if voice:
        out["voice"] = voice
    return out


def split_inline_backing_vocal(line: dict) -> dict:
    """Split a bracketed backing vocal like 'Main line (ooh yeah)' out of a line into 'bg'.

    Leaves lines unchanged if they already have 'bg', have mismatched/unclosed brackets,
    or consist only of bracketed text such as '(Instrumental)'.
    """
    if line.get("bg"):
        return line
    text = line.get("text") or ""
    if "(" not in text and "[" not in text:
        return line

    lead_chars: list[str] = []
    bg_chars: list[str] = []
    in_bracket = [False] * len(text)
    open_brackets: list[str] = []

    for i, ch in enumerate(text):
        if ch in ("(", "["):
            open_brackets.append(ch)
            in_bracket[i] = True
        elif ch in (")", "]"):
            expected = "(" if ch == ")" else "["
            if not open_brackets or open_brackets[-1] != expected:
                return line
            open_brackets.pop()
            in_bracket[i] = True
            if not open_brackets:
                bg_chars.append(" ")
        else:
            if open_brackets:
                in_bracket[i] = True
                bg_chars.append(ch)
            else:
                lead_chars.append(ch)

    if open_brackets:
        return line

    lead_text = _SPACES.sub(" ", "".join(lead_chars).strip())
    bg_text = _SPACES.sub(" ", "".join(bg_chars).strip())
    if not lead_text or not bg_text:
        return line

    lead_words: list[dict] = []
    bg_words: list[dict] = []
    search_from = 0
    for word in line.get("words") or []:
        trimmed = word["text"].strip()
        if not trimmed:
            continue
        start = text.find(trimmed, search_from)
        if start < 0:
            continue
        end = start + len(trimmed)
        search_from = end

        has_lead = False
        has_bg = False
        for idx in range(start, end):
            if not in_bracket[idx]:
                has_lead = True
            elif text[idx] not in "()[]":
                has_bg = True

        if has_lead and not has_bg:
            lead_words.append(word)
        elif has_bg and not has_lead:
            bg_words.append(word)
        elif has_lead and has_bg:
            lead_part = "".join(text[idx] for idx in range(start, end) if not in_bracket[idx])
            bg_part = "".join(text[idx] for idx in range(start, end) if in_bracket[idx] and text[idx] not in "()[]")
            if lead_part.strip():
                lead_words.append({**word, "text": lead_part})
            if bg_part.strip():
                bg_words.append({**word, "text": bg_part})

    cleaned_lead = strip_backing_brackets_words(lead_words)
    cleaned_bg = strip_backing_brackets_words(bg_words)
    bg_start = cleaned_bg[0]["t"] if cleaned_bg else line["t"]
    bg_end = max((w["t"] + max(0, w["d"]) for w in cleaned_bg), default=line.get("end"))

    bg: dict = {"t": bg_start, "text": bg_text}
    if cleaned_bg:
        bg["words"] = cleaned_bg
    if bg_end is not None:
        bg["end"] = bg_end

    out = {**line, "text": lead_text, "bg": bg}
    if cleaned_lead:
        out["words"] = cleaned_lead
    elif "words" in out:
        out.pop("words", None)
    return out


# ---- HTTP mirror & JSON helpers ------------------------------------------------------

def get_json_from_mirrors(
    endpoints,
    params: dict,
    parse,
    *,
    headers: dict = HEADERS,
    timeout: int = 8,
    miss_codes: tuple[int, ...] = (404, 204),
):
    """Query JSON API mirrors in order until one yields a parsed result.

    HTTP statuses in `miss_codes` and empty/null bodies count as a clean miss so the next
    mirror is tried. Network errors and other HTTP failures are remembered while remaining
    mirrors are tried; if at least one mirror answered cleanly, returns None, otherwise
    raises the first failure.
    """
    filtered = {k: v for k, v in params.items() if v is not None and v != ""}
    query = urllib.parse.urlencode(filtered)
    failure = None
    answered = False
    for endpoint in endpoints:
        url = f"{endpoint}?{query}" if query else endpoint
        req = urllib.request.Request(url, headers=headers)
        try:
            with net.urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", 200)
                if status in miss_codes:
                    answered = True
                    continue
                body = resp.read().decode("utf-8", "replace").strip()
            if not body:
                answered = True
                continue
            data = json.loads(body)
            if data is None:
                answered = True
                continue
            if not isinstance(data, dict):
                raise ValueError("lyrics response was not a JSON object")
            parsed = parse(data)
            if parsed is not None:
                return parsed
            answered = True
        except urllib.error.HTTPError as e:
            if e.code in miss_codes:
                answered = True
                continue
            if failure is None:
                failure = e
        except (OSError, ValueError) as e:
            if failure is None:
                failure = e
    if answered:
        return None
    if failure is not None:
        raise failure
    return None


def _json_str(obj: dict, key: str) -> str | None:
    val = obj.get(key)
    return val if isinstance(val, str) else None


def _json_int(obj: dict, key: str) -> int | None:
    val = obj.get(key)
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return round(val)
    if isinstance(val, str):
        try:
            return round(float(val.strip()))
        except ValueError:
            return None
    return None


def _json_bool(obj: dict, key: str) -> bool:
    val = obj.get(key)
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() == "true"
    return False


def _json_obj(obj: dict, key: str) -> dict | None:
    val = obj.get(key)
    return val if isinstance(val, dict) else None


def _json_array(obj: dict, key: str) -> list[dict]:
    val = obj.get(key)
    if not isinstance(val, list):
        return []
    return [item for item in val if isinstance(item, dict)]


def _lyric_translation(original: str, from_source: str | None) -> str | None:
    if not original or not original.strip() or not from_source:
        return None
    cleaned = from_source.strip()
    return cleaned if cleaned and cleaned != original.strip() else None


def _has_word_timing(lines: list[dict]) -> bool:
    vocals = []
    for line in lines:
        if (line.get("text") or "").strip():
            vocals.append(line)
        elif line.get("bg") and (line["bg"].get("text") or "").strip():
            vocals.append(line["bg"])
    if not vocals:
        return False
    timed = sum(
        1 for line in vocals
        if any(w.get("d", 0) > 0 and (w.get("text") or "").strip() for w in (line.get("words") or []))
    )
    return timed > len(vocals) // 2


# ---- enhanced LRC fallback (for LyricsPlus syncedLyrics) -----------------------------

def _parse_lrc_timestamp_ms(minute_text: str, second_text: str, frac_text: str, offset_ms: int) -> int | None:
    try:
        minutes = int(minute_text)
        seconds = int(second_text)
        frac_ms = int((frac_text[:3]).ljust(3, "0")) if frac_text else 0
    except ValueError:
        return None
    raw_ms = minutes * 60_000 + seconds * 1_000 + frac_ms
    return max(0, raw_ms - offset_ms)


def _parse_enhanced_lrc(text: str) -> list[dict]:
    """Parse LRC or enhanced word-timed LRC (<mm:ss.xx>) with optional {agent:} and {bg} tags."""
    offsets = _LRC_OFFSET_TAG.findall(text)
    offset_ms = int(offsets[-1]) if offsets else 0
    raw_lines = []
    for raw in text.splitlines():
        line = _LRC_META_TAG.sub("", raw)
        stamps = [
            ts for m in _LRC_LINE_TAG.finditer(line)
            if (ts := _parse_lrc_timestamp_ms(m[1], m[2], m[3] or "", offset_ms)) is not None
        ]
        if not stamps:
            continue
        body = _LRC_LINE_TAG.sub("", line).strip()
        agent_match = _LRC_AGENT_TAG.search(body)
        voice = agent_match[1].strip() if agent_match and agent_match[1].strip() else None
        if agent_match:
            body = _LRC_AGENT_TAG.sub("", body, count=1).strip()
        is_bg = bool(_LRC_BG_TAG.search(body))
        if is_bg:
            body = _LRC_BG_TAG.sub("", body, count=1).strip()

        word_tags = list(_LRC_WORD_TAG.finditer(body))
        if not word_tags:
            for start_ms in stamps:
                raw_lines.append((start_ms, is_bg, body, [], None, False, voice))
            continue

        base_start = stamps[0]
        segments: list[tuple[int, str]] = []
        active_start = base_start
        trailing_stamp: int | None = None
        leading = body[:word_tags[0].start()]
        if leading:
            segments.append((active_start, leading))
        for i, tag in enumerate(word_tags):
            parsed = _parse_lrc_timestamp_ms(tag[1], tag[2], tag[3] or "", offset_ms)
            if parsed is not None:
                active_start = parsed
            text_start = tag.end()
            text_end = word_tags[i + 1].start() if i + 1 < len(word_tags) else len(body)
            seg = body[text_start:text_end]
            if seg:
                segments.append((active_start, seg))
                trailing_stamp = None
            elif i == len(word_tags) - 1 and parsed is not None:
                trailing_stamp = parsed

        words: list[dict] = []
        for i, (start, seg_text) in enumerate(segments):
            trimmed = seg_text.rstrip() if i == len(segments) - 1 else seg_text
            if not trimmed:
                continue
            next_t = segments[i + 1][0] if i + 1 < len(segments) else trailing_stamp
            dur = max(0, next_t - start) if next_t is not None else -1
            words.append({"t": start, "d": dur, "text": trimmed})
        _trim_last_word(words)
        has_open_last = bool(words and words[-1]["d"] == -1)
        line_text = "".join(w["text"] for w in words).strip()

        for stamp_ms in stamps:
            shift = stamp_ms - base_start
            shifted_words = [{**w, "t": max(0, w["t"] + shift)} for w in words]
            shifted_end = max(0, trailing_stamp + shift) if trailing_stamp is not None else None
            raw_lines.append((stamp_ms, is_bg, line_text, shifted_words, shifted_end, has_open_last, voice))

    raw_lines.sort(key=lambda r: (r[0], r[1]))

    finalized = []
    for idx, (start_ms, is_bg, line_text, words, explicit_end, has_open_last, voice) in enumerate(raw_lines):
        if words and has_open_last:
            next_start = next(
                (r[0] for r in raw_lines[idx + 1:] if r[0] > start_ms and (is_bg or not r[1])),
                None,
            )
            last = words[-1]
            timed_samples = [w for w in words[:-1] if w["d"] > 0 and w["text"].strip()]
            if timed_samples:
                avg = sum(w["d"] for w in timed_samples) / max(1, sum(len(w["text"].strip()) for w in timed_samples))
            else:
                avg = 180.0
            gap = max(0, next_start - last["t"]) if next_start is not None else None
            if gap is not None and gap <= 4000:
                est = gap
            elif gap is not None:
                est = max(200, min(min(4000, gap), round(len(last["text"].strip()) * avg)))
            else:
                est = max(200, min(4000, round(len(last["text"].strip()) * avg)))
            words = words[:-1] + [{**last, "d": est}]
            resolved_end = explicit_end if explicit_end is not None else words[-1]["t"] + words[-1]["d"]
        else:
            resolved_end = explicit_end
        entry: dict = {"t": start_ms, "text": line_text}
        if words:
            entry["words"] = words
        if resolved_end is not None:
            entry["end"] = resolved_end
        if voice:
            entry["voice"] = voice
        finalized.append((is_bg, entry))

    result: list[dict] = []
    for is_bg, parsed in finalized:
        if is_bg:
            bg_text = strip_backing_brackets(parsed["text"])
            bg_words = strip_backing_brackets_words(parsed.get("words") or [])
            if not bg_text:
                continue
            bg_start = bg_words[0]["t"] if bg_words else parsed["t"]
            bg_end = parsed.get("end")
            if bg_end is None and bg_words:
                bg_end = max(w["t"] + max(0, w["d"]) for w in bg_words)
            bg: dict = {"t": bg_start, "text": bg_text}
            if bg_words:
                bg["words"] = bg_words
            if bg_end is not None:
                bg["end"] = bg_end
            if parsed.get("voice"):
                bg["voice"] = parsed["voice"]
            if result:
                parent = result[-1]
                result[-1] = {**parent, "bg": _merge_background(parent.get("bg"), bg)}
            else:
                row: dict = {"t": bg["t"], "text": "", "bg": bg}
                if parsed.get("voice"):
                    row["voice"] = parsed["voice"]
                result.append(row)
        else:
            result.append(split_inline_backing_vocal(parsed))
    return [line for line in result if (line.get("text") or "").strip() or line.get("bg")]


def _with_timestamp_translations(lines: list[dict], by_timestamp: dict[int, str], tolerance_ms: int = 500) -> list[dict]:
    if not by_timestamp:
        return lines
    timestamps = sorted(by_timestamp)
    nearby = []
    for idx, line in enumerate(lines):
        if not (line.get("text") or "").strip():
            continue
        pos = bisect.bisect_left(timestamps, line["t"] - tolerance_ms)
        while pos < len(timestamps):
            ts = timestamps[pos]
            pos += 1
            dist = abs(ts - line["t"])
            if dist > tolerance_ms:
                break
            nearby.append((dist, idx, ts))
    nearby.sort(key=lambda item: item[0])
    used_lines: set[int] = set()
    used_ts: set[int] = set()
    out = list(lines)
    for _, idx, ts in nearby:
        if idx in used_lines or ts in used_ts:
            continue
        used_lines.add(idx)
        used_ts.add(ts)
        line = out[idx]
        if line.get("trans"):
            continue
        tr = _lyric_translation(line["text"], by_timestamp.get(ts))
        if tr:
            out[idx] = {**line, "trans": tr}
    return out


# ---- LyricsPlus parsing --------------------------------------------------------------

@dataclass
class _Syllable:
    text: str
    start: int | None
    duration: int | None
    backing: bool


def _line_end(start: int, duration: int | None) -> int | None:
    if duration is None or duration < 0:
        return None
    return start + duration


def _group_words(syllables: list[_Syllable], line_text: str, end: int | None) -> list[dict]:
    words: list[dict] = []
    cursor = 0
    space_after_prev = False
    for index, part in enumerate(syllables):
        text = part.text.strip()
        if not text:
            space_after_prev = True
            continue
        match = line_text.find(text, cursor)
        # Some providers omit spaces from the timed fragments but include them in the line text.
        space_before_part = part.text[0].isspace() or (
            match >= 0 and any(ch.isspace() for ch in line_text[cursor:match])
        )
        if match >= 0:
            cursor = match + len(text)
        start = part.start if part.start is not None else 0
        stop = _line_end(start, part.duration)
        if stop is None and index + 1 < len(syllables):
            stop = syllables[index + 1].start
        if stop is None:
            stop = end if end is not None else start
        word = {"t": start, "d": max(0, stop - start), "text": text}
        if not words:
            words.append(word)
        elif space_after_prev or space_before_part:
            words[-1] = {**words[-1], "text": words[-1]["text"] + " "}
            words.append(word)
        else:
            prev = words[-1]
            merged_start = min(prev["t"], word["t"])
            merged_end = max(prev["t"] + prev["d"], word["t"] + word["d"])
            words[-1] = {"t": merged_start, "d": merged_end - merged_start, "text": prev["text"] + text}
        space_after_prev = part.text[-1].isspace()
    return words


def _voice_line(
    syllables: list[_Syllable],
    source_text: str,
    start: int | None,
    end: int | None,
    voice: str | None,
    backing: bool = False,
) -> dict | None:
    grouped = _group_words(syllables, source_text, end)
    text = "".join(w["text"] for w in grouped) if grouped else source_text
    display_text = strip_backing_brackets(text) if backing else text
    if not display_text.strip():
        return None
    has_missing_time = any(s.text.strip() and s.start is None for s in syllables)
    if has_missing_time:
        words: list[dict] = []
    elif backing:
        words = strip_backing_brackets_words(grouped)
    else:
        words = grouped
    word_end = max((w["t"] + w["d"] for w in words), default=None)
    line_start = start if start is not None else next((s.start for s in syllables if s.start is not None), None)
    if line_start is None:
        return None
    resolved_end = (word_end if word_end is not None else end) if backing else (end if end is not None else word_end)
    out: dict = {"t": line_start, "text": display_text}
    if words:
        out["words"] = words
    if resolved_end is not None:
        out["end"] = resolved_end
    if voice:
        out["voice"] = voice
    return out


_GENERIC_VOICE_NAME = re.compile(r"^(?:v|voice|vocal)\s*\d+$", re.I)


def _classify_agents(metadata: dict | None) -> tuple[dict[str, str | None], dict[str, str], bool]:
    """Classify metadata.agents into real singer voices vs misparsed credit-role agents.

    Apple-sourced responses keep their agent ids (empty names, Vocal N, or artist names).
    On other sources (e.g. QQ Music), Chinese singer labels map via lyrics.CN_VOICES and
    type=="group" maps to GROUP_VOICE; any other non-empty agent name is a credit role
    that LyricsPlus split off a credit line, so it yields no voice and is recorded for
    credit filtering.
    """
    from . import lyrics

    source = (_json_str(metadata, "source") or "").strip().lower() if metadata else ""
    is_apple = source == "apple"
    agents = _json_obj(metadata, "agents") if metadata else None
    voice_map: dict[str, str | None] = {}
    credit_roles: dict[str, str] = {}
    if not agents:
        return voice_map, credit_roles, is_apple

    for agent_id, info in agents.items():
        if not isinstance(info, dict):
            continue
        keys = [agent_id]
        alias = (_json_str(info, "alias") or "").strip()
        if alias and alias not in keys:
            keys.append(alias)
        agent_type = (_json_str(info, "type") or "").strip().lower()
        agent_name = (_json_str(info, "name") or "").strip()

        if agent_type == "group":
            for k in keys:
                voice_map[k] = GROUP_VOICE
        elif agent_name in lyrics.CN_VOICES:
            mapped = lyrics.CN_VOICES[agent_name]
            for k in keys:
                voice_map[k] = mapped
        elif not agent_name or _GENERIC_VOICE_NAME.match(agent_name) or is_apple:
            for k in keys:
                voice_map[k] = GROUP_VOICE if k.lower() == GROUP_VOICE else k
        else:
            for k in keys:
                voice_map[k] = None
                credit_roles[k] = agent_name

    return voice_map, credit_roles, is_apple


def _map_voice(raw_singer: str | None, voice_map: dict[str, str | None]) -> str | None:
    singer = (raw_singer or "").strip()
    if not singer:
        return None
    if singer in voice_map:
        return voice_map[singer]
    if singer.lower() == GROUP_VOICE:
        return GROUP_VOICE
    return singer


def _parse_line(row: dict, voice_map: dict[str, str | None]) -> tuple[dict, str | None] | None:
    text = (_json_str(row, "text") or "").strip()
    raw_start = _json_int(row, "time")
    start = raw_start if raw_start is not None and raw_start >= 0 else None
    end = _line_end(start, _json_int(row, "duration")) if start is not None else None
    element = _json_obj(row, "element")
    raw_singer = ((_json_str(element, "singer") or "").strip() or None) if element else None
    voice = _map_voice(raw_singer, voice_map)
    backing_row = _json_bool(element, "isBackground") if element else False

    parts: list[_Syllable] = []
    for item in _json_array(row, "syllabus"):
        part_text = _json_str(item, "text")
        if not part_text:
            continue
        p_start = _json_int(item, "time")
        parts.append(_Syllable(
            text=part_text,
            start=p_start if p_start is not None and p_start >= 0 else None,
            duration=_json_int(item, "duration"),
            backing=backing_row or _json_bool(item, "isBackground"),
        ))

    lead = [p for p in parts if not p.backing]
    backing = [p for p in parts if p.backing]

    if lead:
        lead_line = _voice_line(lead, text, start, end, voice, backing=False)
    elif not backing and not backing_row:
        lead_line = _voice_line([], text, start, end, voice, backing=False)
    else:
        lead_line = None

    if backing:
        bg_start = next((p.start for p in backing if p.start is not None), None)
        if bg_start is None:
            bg_start = start
        background = _voice_line(backing, text, bg_start, end, voice, backing=True)
    elif backing_row:
        background = _voice_line([], text, start, end, voice, backing=True)
    else:
        background = None

    if lead_line is not None:
        if background is not None:
            lead_line["bg"] = background
        tr_obj = _json_obj(row, "translation")
        tr = _lyric_translation(lead_line["text"], _json_str(tr_obj, "text") if tr_obj else None)
        if tr:
            lead_line["trans"] = tr
        return lead_line, raw_singer

    if background is not None:
        out: dict = {"t": background["t"], "text": "", "bg": background}
        if background.get("voice"):
            out["voice"] = background["voice"]
        return out, raw_singer

    return None


def _attach_backing_rows(items: list[tuple[dict, str | None]]) -> list[tuple[dict, str | None]]:
    out: list[tuple[dict, str | None]] = []
    for line, raw_singer in items:
        bg = line.get("bg")
        if (
            not (line.get("text") or "").strip()
            and bg is not None
            and out
            and (out[-1][0].get("text") or "").strip()
            and not out[-1][0].get("bg")
        ):
            prev_line, prev_singer = out[-1]
            out[-1] = ({**prev_line, "bg": bg}, prev_singer)
        else:
            out.append((line, raw_singer))
    return out


def _drop_credit_lines(items: list[tuple[dict, str | None]], credit_roles: dict[str, str]) -> list[dict]:
    """Strip opening/closing credits using lyrics_qq._without_credits.

    When LyricsPlus split a credit line like "混音工程：杨大纬" into an agent named "混音工程"
    and text "杨大纬", the role is carried over onto subsequent sung lines; reconstructing
    "role：text" only where a credit-role agent is introduced lets _without_credits drop the
    credit rows while keeping the sung lyrics that inherited the sticky agent.
    """
    from . import lyrics_qq

    if not items:
        return []
    prev_singer: str | None = None
    tagged: list[dict] = []
    for line, raw_singer in items:
        text = (line.get("text") or "").strip()
        role = credit_roles.get(raw_singer) if raw_singer else None
        if role and raw_singer != prev_singer and text:
            check_text = f"{role}：{text}"
        else:
            check_text = text
        if raw_singer:
            prev_singer = raw_singer
        tagged.append({"text": check_text, "_line": line})
    return [entry["_line"] for entry in lyrics_qq._without_credits(tagged)]


def parse_lyrics_plus(response: dict, *, parse_ttml_fn=None) -> dict | None:
    """Parse a LyricsPlus v2 JSON response into {"synced", "lines"}, or None if empty."""
    if not isinstance(response, dict):
        return None
    resp_type = (_json_str(response, "type") or "").strip()
    metadata = _json_obj(response, "metadata")
    voice_map, credit_roles, is_apple = _classify_agents(metadata)

    if resp_type.lower() == "none":
        structured: list[dict] = []
    else:
        parsed_rows = [
            parsed for item in _json_array(response, "lyrics")
            if (parsed := _parse_line(item, voice_map)) is not None
        ]
        parsed_rows.sort(key=lambda pair: (pair[0]["t"], not bool((pair[0].get("text") or "").strip())))
        attached = _attach_backing_rows(parsed_rows)
        if is_apple:
            structured = [line for line, _ in attached]
        else:
            structured = _drop_credit_lines(attached, credit_roles)

    if _has_word_timing(structured):
        lines = structured
    else:
        synced_raw = _json_str(response, "syncedLyrics")
        synced: list[dict] = []
        if synced_raw and synced_raw.strip():
            trimmed = synced_raw.lstrip()
            if parse_ttml_fn is not None and (
                trimmed[:3].lower() == "<tt" or (trimmed[:5].lower() == "<?xml" and "<tt" in trimmed.lower())
            ):
                synced = (parse_ttml_fn(synced_raw) or {}).get("lines") or []
            else:
                synced = _parse_enhanced_lrc(synced_raw)
        if _has_word_timing(synced):
            tr_map = {l["t"]: l["trans"] for l in structured if l.get("trans")}
            lines = _with_timestamp_translations(synced, tr_map)
        else:
            lines = structured or synced

    if not lines:
        return None
    return {"synced": True, "lines": lines}


# ---- track query & fetcher -----------------------------------------------------------

def _track_query(track: dict) -> tuple[str, str, int | float | None, str | None]:
    original = _SPACES.sub(" ", (track.get("name") or "").strip())
    title = original
    while True:
        m = _VIDEO_SUFFIX.search(title)
        if not m:
            break
        title = title[:m.start()].rstrip()
    title = title or original

    raw_artists = track.get("artists") or ""
    seen: list[str] = []
    for part in raw_artists.split(","):
        cleaned = _TOPIC_SUFFIX.sub("", _SPACES.sub(" ", part.strip())).strip()
        if cleaned and cleaned not in seen:
            seen.append(cleaned)
    artist = ", ".join(seen)

    dur_ms = track.get("durationMs") or 0
    duration: int | float | None = None
    if isinstance(dur_ms, (int, float)) and dur_ms > 0:
        sec = dur_ms / 1000
        duration = int(sec) if sec == int(sec) else round(sec, 3)

    video_id = (track.get("videoId") or "").strip() or None
    return title, artist, duration, video_id


def fetch_lyrics_plus(track: dict, *, parse_ttml_fn=None) -> dict | None:
    """Fetch lyrics from LyricsPlus mirrors in order, returning {"synced", "lines"} or None."""
    title, artist, duration, video_id = _track_query(track)
    if not title or not artist:
        return None
    params = {
        "title": title,
        "artist": artist,
        "duration": duration,
        "id": video_id,
    }
    return get_json_from_mirrors(
        ENDPOINTS,
        params,
        lambda data: parse_lyrics_plus(data, parse_ttml_fn=parse_ttml_fn),
    )
