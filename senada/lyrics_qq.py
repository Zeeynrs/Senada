"""QQ Music's desktop search, lyrics endpoint, and word-timed QRC format."""

# Portions adapted from Mochy Music (https://github.com/realidkroo/Mochy-Music, commit 3071023), GPL-3.0.
# The QRC cipher is ported from Senada Mobile's QqQrcCrypto.kt (GPL-3.0).

import base64
import bisect
import html
import json
import re
import struct
import urllib.parse
import zlib

from . import matching

MUSICU_URL = "https://u.y.qq.com/cgi-bin/musicu.fcg"
SUGGESTIONS_URL = "https://c.y.qq.com/splcloud/fcgi-bin/smartbox_new.fcg"
LYRIC_MODULE = "music.musichallSong.PlayLyricInfo"
MAX_SONGS = 3

QRC_KEY = b"!@#)(*$%123ZXC!@!@#)(NHL"
KEY_SHIFTS = (1, 1, 2, 2, 2, 2, 2, 2, 1, 2, 2, 2, 2, 2, 2, 1)
KEY_PERM_C = (
    56, 48, 40, 32, 24, 16, 8, 0, 57, 49, 41, 33, 25, 17,
    9, 1, 58, 50, 42, 34, 26, 18, 10, 2, 59, 51, 43, 35,
)
KEY_PERM_D = (
    62, 54, 46, 38, 30, 22, 14, 6, 61, 53, 45, 37, 29, 21,
    13, 5, 60, 52, 44, 36, 28, 20, 12, 4, 27, 19, 11, 3,
)
KEY_COMPRESSION = (
    13, 16, 10, 23, 0, 4, 2, 27, 14, 5, 20, 9,
    22, 18, 11, 3, 25, 7, 15, 6, 26, 19, 12, 1,
    40, 51, 30, 36, 46, 54, 29, 39, 50, 44, 32, 47,
    43, 48, 38, 55, 33, 52, 45, 41, 49, 35, 28, 31,
)
IP_LEFT = (
    57, 49, 41, 33, 25, 17, 9, 1, 59, 51, 43, 35, 27, 19, 11, 3,
    61, 53, 45, 37, 29, 21, 13, 5, 63, 55, 47, 39, 31, 23, 15, 7,
)
IP_RIGHT = (
    56, 48, 40, 32, 24, 16, 8, 0, 58, 50, 42, 34, 26, 18, 10, 2,
    60, 52, 44, 36, 28, 20, 12, 4, 62, 54, 46, 38, 30, 22, 14, 6,
)
P_BOX = (
    15, 6, 19, 20, 28, 11, 27, 16, 0, 14, 22, 25, 4, 17, 30, 9,
    1, 7, 23, 13, 31, 26, 2, 8, 18, 12, 29, 5, 21, 10, 3, 24,
)
SBOXES = (
    (
        14, 4, 13, 1, 2, 15, 11, 8, 3, 10, 6, 12, 5, 9, 0, 7,
        0, 15, 7, 4, 14, 2, 13, 1, 10, 6, 12, 11, 9, 5, 3, 8,
        4, 1, 14, 8, 13, 6, 2, 11, 15, 12, 9, 7, 3, 10, 5, 0,
        15, 12, 8, 2, 4, 9, 1, 7, 5, 11, 3, 14, 10, 0, 6, 13,
    ),
    (
        15, 1, 8, 14, 6, 11, 3, 4, 9, 7, 2, 13, 12, 0, 5, 10,
        3, 13, 4, 7, 15, 2, 8, 15, 12, 0, 1, 10, 6, 9, 11, 5,
        0, 14, 7, 11, 10, 4, 13, 1, 5, 8, 12, 6, 9, 3, 2, 15,
        13, 8, 10, 1, 3, 15, 4, 2, 11, 6, 7, 12, 0, 5, 14, 9,
    ),
    (
        10, 0, 9, 14, 6, 3, 15, 5, 1, 13, 12, 7, 11, 4, 2, 8,
        13, 7, 0, 9, 3, 4, 6, 10, 2, 8, 5, 14, 12, 11, 15, 1,
        13, 6, 4, 9, 8, 15, 3, 0, 11, 1, 2, 12, 5, 10, 14, 7,
        1, 10, 13, 0, 6, 9, 8, 7, 4, 15, 14, 3, 11, 5, 2, 12,
    ),
    (
        7, 13, 14, 3, 0, 6, 9, 10, 1, 2, 8, 5, 11, 12, 4, 15,
        13, 8, 11, 5, 6, 15, 0, 3, 4, 7, 2, 12, 1, 10, 14, 9,
        10, 6, 9, 0, 12, 11, 7, 13, 15, 1, 3, 14, 5, 2, 8, 4,
        3, 15, 0, 6, 10, 10, 13, 8, 9, 4, 5, 11, 12, 7, 2, 14,
    ),
    (
        2, 12, 4, 1, 7, 10, 11, 6, 8, 5, 3, 15, 13, 0, 14, 9,
        14, 11, 2, 12, 4, 7, 13, 1, 5, 0, 15, 10, 3, 9, 8, 6,
        4, 2, 1, 11, 10, 13, 7, 8, 15, 9, 12, 5, 6, 3, 0, 14,
        11, 8, 12, 7, 1, 14, 2, 13, 6, 15, 0, 9, 10, 4, 5, 3,
    ),
    (
        12, 1, 10, 15, 9, 2, 6, 8, 0, 13, 3, 4, 14, 7, 5, 11,
        10, 15, 4, 2, 7, 12, 9, 5, 6, 1, 13, 14, 0, 11, 3, 8,
        9, 14, 15, 5, 2, 8, 12, 3, 7, 0, 4, 10, 1, 13, 11, 6,
        4, 3, 2, 12, 9, 5, 15, 10, 11, 14, 1, 7, 6, 0, 8, 13,
    ),
    (
        4, 11, 2, 14, 15, 0, 8, 13, 3, 12, 9, 7, 5, 10, 6, 1,
        13, 0, 11, 7, 4, 9, 1, 10, 14, 3, 5, 12, 2, 15, 8, 6,
        1, 4, 11, 13, 12, 3, 7, 14, 10, 15, 6, 8, 0, 5, 9, 2,
        6, 11, 13, 8, 1, 4, 10, 7, 9, 5, 0, 15, 14, 2, 3, 12,
    ),
    (
        13, 2, 8, 4, 6, 15, 11, 1, 10, 9, 3, 14, 5, 0, 12, 7,
        1, 15, 13, 8, 10, 3, 7, 4, 12, 5, 6, 11, 0, 14, 9, 2,
        7, 11, 4, 1, 9, 12, 14, 2, 0, 6, 10, 13, 15, 3, 5, 8,
        2, 1, 14, 7, 4, 10, 8, 13, 15, 12, 9, 0, 3, 5, 6, 11,
    ),
)
INITIAL_PERM = IP_LEFT + IP_RIGHT
FINAL_PERM = tuple(INITIAL_PERM.index(bit) for bit in range(64))
QRC_MAX_TEXT = 4 * 1024 * 1024


def _permute(value, width, positions):
    result = 0
    for position in positions:
        result = (result << 1) | ((value >> (width - 1 - position)) & 1)
    return result


def _qq_block(block):
    # QQ reads each 32-bit half in reverse byte order.
    left, right = struct.unpack("<II", block)
    return (left << 32) | right


def _des_schedule(key):
    value = _qq_block(key)
    left = _permute(value, 64, KEY_PERM_C)
    right = _permute(value, 64, KEY_PERM_D)
    schedule = []
    for shift in KEY_SHIFTS:
        left = ((left << shift) | (left >> (28 - shift))) & 0xfffffff
        right = ((right << shift) | (right >> (28 - shift))) & 0xfffffff
        first = _permute(left, 28, KEY_COMPRESSION[:24])
        # QQ's right-half indexes are one bit ahead of standard DES.
        second = _permute(right << 4, 32, (bit - 27 for bit in KEY_COMPRESSION[24:]))
        round_key = (first << 24) | second
        schedule.append(tuple((round_key >> shift) & 63 for shift in range(42, -1, -6)))
    return tuple(schedule)


QRC_SCHEDULES = (
    _des_schedule(QRC_KEY[16:24])[::-1],
    _des_schedule(QRC_KEY[8:16]),
    _des_schedule(QRC_KEY[:8])[::-1],
)


def _sbox_index(bits):
    return (bits & 0x20) | ((bits & 1) << 4) | ((bits >> 1) & 15)


# Fold the round's P permutation into the S-box lookups. QQ also uses the two
# nonstandard S-box entries from Mobile (S2 row 1 column 7 and S4 row 3 column 5).
SBOX_PERM = tuple(
    tuple(_permute(box[_sbox_index(bits)] << (28 - 4 * index), 32, P_BOX) for bits in range(64))
    for index, box in enumerate(SBOXES)
)


def _qrc_cipher(data, schedules):
    output = bytearray()
    for offset in range(0, len(data), 8):
        block = _permute(_qq_block(data[offset:offset + 8]), 64, INITIAL_PERM)
        left, right = block >> 32, block & 0xffffffff
        for schedule in schedules:
            for round_key in schedule:
                # Expand overlapping six-bit groups, wrapping the outermost bits.
                expanded = ((right & 1) << 33) | (right << 1) | (right >> 31)
                mixed = 0
                for shift, table, key in zip(range(28, -1, -4), SBOX_PERM, round_key):
                    mixed |= table[((expanded >> shift) & 63) ^ key]
                left, right = right, left ^ mixed
            left, right = right, left
        block = _permute((left << 32) | right, 64, FINAL_PERM)
        output.extend(struct.pack("<II", block >> 32, block & 0xffffffff))
    return bytes(output)


def _decrypt_qrc(payload):
    try:
        data = bytes.fromhex(payload)
        if not data or len(data) % 8:
            return None
        stream = zlib.decompressobj()
        text = stream.decompress(_qrc_cipher(data, QRC_SCHEDULES), QRC_MAX_TEXT)
        if stream.eof:
            return text.decode("utf-8-sig")
    except (ValueError, zlib.error):
        pass
    return None


QRC_LINE = re.compile(r"^\[(\d+),\d+\](.*)$")
QRC_STAMP = re.compile(r"\((\d+),(\d+)(?:,-?\d+)?\)")
LRC_STAMP = re.compile(r"\[(\d+):([0-5]?\d)(?:[.:](\d+))?\]")
OFFSET = re.compile(r"\[offset:\s*([+-]?\d+)\s*\]", re.I)
QRC_CONTENT = re.compile(r'\bLyricContent\s*=\s*"(.*?)"\s*/>', re.I | re.S)
XML_ENTITY = re.compile(r"&(?:amp|lt|gt|quot|apos|#\d+|#[xX][0-9a-fA-F]+);")
METADATA = re.compile(r"^\[[a-z]+:.*\]$", re.I)
CREDIT = re.compile(r"^[^:：]{1,24}[:：].+$")
HEX_PAYLOAD = re.compile(r"(?:[0-9a-fA-F]{16})+")


def _decode_text(raw):
    if not isinstance(raw, str):
        return ""
    text = raw.strip().lstrip("\ufeff").strip()
    if HEX_PAYLOAD.fullmatch(text):
        text = _decrypt_qrc(text) or ""
    elif text and not text.startswith(("[", "<")):
        try:
            compact = "".join(text.split())
            data = base64.b64decode(compact + "=" * (-len(compact) % 4), validate=True)
            decoded = data.decode("utf-8-sig")
            if all(char.isprintable() or char in "\r\n\t" for char in decoded):
                text = decoded
        except ValueError:
            pass
    # QQ sometimes leaves literal quotes inside the attribute value.
    match = QRC_CONTENT.search(text)
    if match:
        text = XML_ENTITY.sub(lambda m: html.unescape(m[0]), match[1])
    return text.lstrip("\ufeff")


def _offset(text):
    offsets = OFFSET.findall(text)
    return int(offsets[-1]) if offsets else 0


def parse_qrc(text):
    """Read QQ's absolute millisecond timestamps and keep each word's attached text."""
    offset = _offset(text)
    lines = []
    for raw in text.splitlines():
        match = QRC_LINE.fullmatch(raw.strip())
        if not match:
            continue
        start, body = match.groups()
        words, cursor = [], 0
        for stamp in QRC_STAMP.finditer(body):
            chunk = body[cursor:stamp.start()]
            cursor = stamp.end()
            if not chunk.strip():
                if chunk and words and not words[-1]["text"].endswith(" "):
                    words[-1]["text"] += " "
                continue
            words.append({"t": max(0, int(stamp[1]) - offset), "d": int(stamp[2]),
                          "text": chunk if words else chunk.lstrip()})
        line = {"t": max(0, int(start) - offset), "text": body.strip()}
        if words:
            words[-1]["text"] = (words[-1]["text"] + body[cursor:]).rstrip()
            line.update(text="".join(word["text"] for word in words), words=words)
        elif cursor:
            line["text"] = body[cursor:].strip()
        if line["text"]:
            lines.append(line)
    return sorted(lines, key=lambda line: line["t"])


def _timed_lines(text):
    qrc = parse_qrc(text)
    if qrc:
        return qrc
    offset = _offset(text)
    lines = []
    for raw in text.splitlines():
        content = LRC_STAMP.sub("", raw).strip()
        for minutes, seconds, fraction in LRC_STAMP.findall(raw):
            # Keep timestamps exact when pairing centisecond LRC with millisecond QRC.
            millis = int(fraction[:3].ljust(3, "0"))
            time = (int(minutes) * 60 + int(seconds)) * 1000 + millis - offset
            lines.append({"t": max(0, time), "text": content})
    return sorted(lines, key=lambda line: line["t"])


def _without_credits(lines):
    from . import lyrics

    def is_credit(line):
        text = line["text"]
        if not CREDIT.fullmatch(text) or lyrics.CN_VOICE.match(text):
            return False
        label = re.split(r"[:：]", text, maxsplit=1)[0]
        return sum(bool(word) for word in label.split(" ")) <= 4

    # As on Mobile, cut through the last opening credit and from the first closing credit.
    # Peel off trailing credits first so they cannot count as opening credits on a short song.
    end = len(lines)
    while end and is_credit(lines[end - 1]):
        end -= 1
    head = max((i + 1 for i, line in enumerate(lines[:min(end, 15)]) if is_credit(line)), default=0)
    tail = next((i for i in range(max(head, len(lines) - 6), end) if is_credit(lines[i])), end)
    return lines[head:tail]


def _attach_extra(lines, field, raw):
    extras = {line["t"]: line["text"] for line in _timed_lines(_decode_text(raw))
              if line["text"] and line["text"] != "//"}
    times = sorted(extras)
    for line in lines:
        time = line["t"]
        index = bisect.bisect_left(times, time)
        nearby = times[max(0, index - 1):index + 1]
        if nearby:
            nearest = min(nearby, key=lambda t: abs(t - time))
            # QQ often truncates supplemental LRC timestamps to centiseconds.
            if abs(nearest - time) <= 9:
                line[field] = extras[nearest]


def _parse_payload(data):
    from . import lyrics

    text = _decode_text(data.get("lyric"))
    if "纯音乐" in text or "純音樂" in text:
        return lyrics._instrumental()
    lines = _timed_lines(text)
    synced = bool(lines)
    if not synced:
        lines = [{"t": 0, "text": raw.strip()} for raw in text.splitlines() if not METADATA.fullmatch(raw.strip())]
    lines = [lyrics.take_cn_voice(line) for line in _without_credits([line for line in lines if line["text"]])]
    if not lines:
        return None
    if synced:
        _attach_extra(lines, "trans", data.get("trans"))
        _attach_extra(lines, "roman", data.get("roma"))
    return {"synced": synced, "lines": lines}


def _musicu(module, method, params):
    from . import lyrics

    payload = {"comm": {"ct": "19", "cv": "1859", "uin": "0"},
               "req": {"module": module, "method": method, "param": params}}
    root = lyrics._get_json(MUSICU_URL, {**lyrics.HEADERS, "Content-Type": "application/json"},
                            json.dumps(payload, ensure_ascii=False).encode()) or {}
    request = root.get("req") or {}
    return (request.get("data") or {}) if request.get("code") in (None, 0, "0") else {}


def _song(hit):
    try:
        song_id = int(hit.get("id") or 0)
        duration = int(hit.get("interval") or 0) * 1000
    except (TypeError, ValueError):
        return None
    mid = (hit.get("mid") or "").strip()
    if not song_id or not mid:
        return None
    singers = hit.get("singer")
    artists = singers if isinstance(singers, str) else ", ".join(a.get("name") or "" for a in singers or [])
    return {"id": song_id, "mid": mid, "name": hit.get("name") or hit.get("title") or "",
            "artists": artists, "durationMs": duration, "album": (hit.get("album") or {}).get("name") or ""}


def _songs(items):
    return [song for hit in items or [] if isinstance(hit, dict) and (song := _song(hit))]


def _suggestions(track, query):
    from . import lyrics

    url = SUGGESTIONS_URL + "?" + urllib.parse.urlencode({"key": query, "format": "json"})
    root = lyrics._get_json(url, lyrics.HEADERS) or {}
    items = ((root.get("data") or {}).get("song") or {}).get("itemlist")
    candidates = matching.rank(track, _songs(items))
    for song in candidates[:MAX_SONGS]:
        # Suggestions omit durations. Check details before choosing a recording.
        try:
            details = _musicu("music.pf_song_detail_svr", "get_song_detail_yqq", {"song_mid": song["mid"]})
        except (OSError, ValueError):
            details = {}
        info = details.get("track_info") or {}
        updated = _song({"id": song["id"], "mid": song["mid"], **info})
        if updated:
            for name in ("name", "artists", "durationMs", "album"):
                if updated[name]:
                    song[name] = updated[name]
        yield song


def _rank(track, songs):
    return [song for song in matching.rank(track, songs) if song["match"]["score"] >= matching.MINIMUM]


def _search(track):
    query = matching.search_query(track)
    try:
        data = _musicu("music.search.SearchCgiService", "DoSearchForQQMusicDesktop",
                       {"query": query, "num_per_page": 10, "page_num": 1, "search_type": 0})
    except (OSError, ValueError):
        data = {}
    songs = ((data.get("body") or {}).get("song") or {}).get("list")
    if ranked := _rank(track, _songs(songs)):
        return ranked
    # QQ sometimes withholds desktop search results. Smartbox can still find the song.
    if ranked := _rank(track, _suggestions(track, query)):
        return ranked
    title = matching.search_query({"name": track["name"]})
    return _rank(track, _suggestions(track, title)) if title != query else []


def _fetch_song(song):
    params = {"songID": song["id"], "songMID": song["mid"], "trans": 1, "roma": 1}
    qrc = _musicu(LYRIC_MODULE, "GetPlayLyricInfo",
                  {**params, "qrc": 1, "crypt": 1, "lrc_t": 0, "qrc_t": 0, "roma_t": 0, "trans_t": 0})
    result = _parse_payload(qrc)
    if result and result["synced"]:
        return result
    try:
        lrc = _musicu(LYRIC_MODULE, "GetPlayLyricInfo", params)
    except (OSError, ValueError):
        if result:
            return result
        raise
    for field in ("trans", "roma"):
        if not lrc.get(field):
            lrc[field] = qrc.get(field)
    parsed = _parse_payload(lrc)
    return parsed if parsed and parsed["synced"] else result or parsed


def fetch_qqmusic(track):
    """Get the best matched lyrics, preferring QRC over line-timed or plain lyrics."""
    if not (track.get("name") or "").strip():
        return None
    fallback, failure = None, None
    for song in _search(track)[:MAX_SONGS]:
        try:
            found = _fetch_song(song)
        except (OSError, ValueError) as error:
            failure = failure or error
            continue
        if not found:
            continue
        if any(line.get("words") for line in found["lines"]):
            return found
        if fallback is None or (found["synced"] and not fallback["synced"]):
            fallback = found
    if fallback is None and failure:
        raise failure
    return fallback
