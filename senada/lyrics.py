"""Lyrics from several free sources, chosen in Settings or from the lyrics panel.

  betterlyrics  BetterLyrics (https://betterlyrics.org), timed word by word, often
                with a romanization and an English translation of each line
  lyricsplus    LyricsPlus (https://lyricsplus.binimum.org), timed word by word with
                duet voices and backing vocals
  lrclib        LRCLIB (https://lrclib.net), a free public lyrics database
  kugou         KuGou Music, strong on Chinese, Japanese and Korean songs, word by word
  ytmusic       YouTube Music's own lyrics for the playing video (timed where it has them)
  netease       NetEase Cloud Music, large catalogue of synced lyrics, word by word for
                many songs (its YRC format), otherwise per line (LRC)
  auto          the sources above in that order: the first lyrics timed per word win, then
                the first synced ones, otherwise the first plain ones

Each line is {"t": start in ms, "text"}; word-timed sources add "words": [{"t", "d", "text"}]
(start and length in ms, the text with the space after it, so the words join up to the line),
and a line can carry "roman" (its romanization), "trans" (an English translation), "voice"
(who sings it in a duet) and "bg" ({"t", "text", "words"?, "end"?} for a backing vocal).
"""

import base64
import bisect
from collections import Counter
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib

from PySide6.QtCore import Property, QObject, Signal, Slot

from . import i18n, lyrics_plus, matching, net, ytmusic
from .config import CONFIG_DIR, read_json, write_private
from .lyrics_qq import fetch_qqmusic
from .lru import BoundedCache

OFFSET_FILE = CONFIG_DIR / "lyrics_offsets.json"
LYRICS_CACHE_LIMIT = 30  # songs whose lyrics (and translations) stay in memory
LYRIC_LEAD_MS = 250  # show the next phrase just ahead of the vocal
# karaoke for lyrics timed per line (see with_line_ends): how long a line is likely sung
PACE_PERCENTILE = 0.25  # the song's pace: the time a letter takes in its quicker lines
PACE_SLACK = 1.25       # room for a held note
MIN_PACE_LINES = 4      # timed lines needed to tell the pace
MIN_PACE_GAP_MS = 200   # closer lines (stamps a hair apart) say nothing about the pace
MIN_LINE_MS = 1000      # even a short line ("Oh") is sung for this long

LRC_LINE = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
HEADERS = {"User-Agent": "Senada/0.1 (desktop music player)"}

SOURCES = ("auto", "betterlyrics", "lyricsplus", "lrclib", "kugou", "qqmusic", "ytmusic", "netease")
# word-timed lyrics first, so karaoke can follow the singer where they exist
AUTO_ORDER = ("betterlyrics", "lyricsplus", "lrclib", "kugou", "qqmusic", "ytmusic", "netease")
# after lyrics timed only per line, auto still asks these: they may have the words timed
WORD_SOURCES = ("lyricsplus", "kugou", "qqmusic", "netease")
SOURCE_NAMES = {"file": "LRC", "betterlyrics": "BetterLyrics", "lyricsplus": "LyricsPlus", "lrclib": "LRCLIB",
                "kugou": "KuGou", "qqmusic": "QQ Music", "ytmusic": "YouTube Music", "netease": "NetEase"}


def parse_lrc(text: str):
    lines = []
    for raw in text.splitlines():
        stamps = LRC_LINE.findall(raw)
        words = LRC_LINE.sub("", raw).strip()
        for m, s in stamps:
            lines.append({"t": int((int(m) * 60 + float(s)) * 1000), "text": words})
    lines.sort(key=lambda l: l["t"])
    return lines


def _letters(text: str) -> int:
    return sum(1 for ch in text if not ch.isspace())


def with_line_ends(lines: list[dict]) -> list[dict]:
    """The lines of synced lyrics given an "end": about when the singing of the line is over.
    Karaoke fills a line up to there instead of up to the next line, which may come after a
    long instrumental break, and the interlude dots show in the time between. A line timed
    per word ends with its last word. For one timed only per line the song's own pace decides
    it: the time a letter takes in its quicker lines (PACE_PERCENTILE), lines sung back to
    back, with some room (PACE_SLACK) for a held note. No end passes the next line; empty
    lines are left as they are, and the given lines are not changed."""
    gaps = [(l, n["t"] - l["t"]) for l, n in zip(lines, lines[1:])] + [(lines[-1], None)] if lines else []
    rates = sorted(gap / _letters(l["text"]) for l, gap in gaps
                   if gap and gap >= MIN_PACE_GAP_MS and _letters(l["text"]) and not l.get("words"))
    ms_per_letter = rates[int(len(rates) * PACE_PERCENTILE)] * PACE_SLACK if len(rates) >= MIN_PACE_LINES else None
    out = []
    for line, gap in gaps:
        letters = _letters(line["text"])
        bg = line.get("bg")
        if isinstance(bg, dict) and bg.get("words") and bg.get("end") is None:
            bg_end = max(w["t"] + max(0, w["d"]) for w in bg["words"])
            if bg_end >= bg.get("t", 0):
                line = {**line, "bg": {**bg, "end": bg_end}}
        if line.get("words"):
            end = max(w["t"] + w["d"] for w in line["words"])
            if gap is not None and gap > 0:
                end = min(end, line["t"] + gap)
            out.append({**line, "end": end} if end > line["t"] else line)
        elif not letters or (gap is not None and gap <= 0):
            out.append(line)
        elif ms_per_letter is None:  # too few lines to tell the pace: up to the next line
            out.append(line if gap is None else {**line, "end": line["t"] + gap})
        else:
            sung = max(MIN_LINE_MS, round(letters * ms_per_letter))
            out.append({**line, "end": line["t"] + (sung if gap is None else min(gap, sung))})
    return out


# ---- duets ----------------------------------------------------------------------
# A line may say who sings it, its "voice": "v1", "v2", … (BetterLyrics), or all of them together
# (GROUP_VOICE). When two or more sing a song, the lyrics are laid out like a conversation, as in
# Senada Mobile: the lead voice on the left, the other on the right, the lines they sing
# together in the middle.

XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
LEAD_VOICE, GROUP_VOICE = "v1", "v1000"
# KuGou and NetEase begin a line of a duet with who sings it: 男 a man, 女 a woman, 合 both
CN_VOICE = re.compile(r"^\s*(男|女|合唱|合)\s*[:：]\s*(?=\S)")
CN_VOICES = {"男": LEAD_VOICE, "女": "v2", "合": GROUP_VOICE, "合唱": GROUP_VOICE}


def take_cn_voice(line: dict) -> dict:
    """A line from KuGou or NetEase that starts with who sings it ("男：", "女：", "合："): that
    taken off its text (and its words) and kept as its "voice"; any other line as it is."""
    words = line.get("words") or []
    said = "".join(w["text"] for w in words) if words else line["text"]
    m = CN_VOICE.match(said)
    if not m:
        return line
    out = {**line, "voice": CN_VOICES[m[1]]}
    if not words:
        out["text"] = said[m.end():].strip()
        return out
    cut, kept = m.end(), []
    for w in words:
        if cut >= len(w["text"]):
            cut -= len(w["text"])
            continue
        kept.append({**w, "text": w["text"][cut:]} if cut else w)
        cut = 0
    kept[0] = {**kept[0], "text": kept[0]["text"].lstrip()}
    out["words"] = kept
    out["text"] = "".join(w["text"] for w in kept).strip()
    return out


def with_duet_sides(lines: list[dict]) -> list[dict]:
    """The lines of a song two or more voices sing, each given its "side": "start" (the lead
    voice, v1 where there is one), "end" (the others) or "center" (sung together); a line that
    does not say who sings it goes with the lead voice. A voice that sings only one line
    (other than GROUP_VOICE) does not by itself turn a song into a duet."""
    counts = Counter(l.get("voice") or LEAD_VOICE for l in lines if (l.get("text") or "").strip())
    voices = [v for v, n in counts.items() if n >= 2 or v == GROUP_VOICE]
    if len(voices) < 2:
        return lines
    lead = LEAD_VOICE if LEAD_VOICE in voices else voices[0]

    def side(voice):
        return "center" if voice == GROUP_VOICE else "start" if voice == lead else "end"

    return [{**l, "side": side(l.get("voice") or lead)} for l in lines]


def _plain(text: str):
    return {"synced": False, "lines": [{"t": 0, "text": l} for l in text.strip().splitlines()]}


def _instrumental():
    return {"synced": False, "lines": [{"t": 0, "text": "♪ Instrumental ♪"}]}


def _get_json(url, headers=HEADERS, data=None, timeout=10):
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with net.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


# ---- LRCLIB ----------------------------------------------------------------------

def _lrclib(path, **params):
    return _get_json("https://lrclib.net/api" + path + "?" + urllib.parse.urlencode(params))


def fetch_lrclib(track: dict):
    params = {"track_name": track["name"], "artist_name": matching.first_artist(track["artists"])}
    hit = _lrclib("/get", **params, album_name=track.get("album", ""),
                  duration=round(track.get("durationMs", 0) / 1000))
    if not hit or not (hit.get("syncedLyrics") or hit.get("plainLyrics")):
        results = _lrclib("/search", **params) or []
        hit = next((r for r in results if r.get("syncedLyrics")), None) or \
            next((r for r in results if r.get("plainLyrics")), None) or \
            next((r for r in results if r.get("instrumental")), None)
    if not hit:
        return None
    if hit.get("syncedLyrics"):
        return {"synced": True, "lines": parse_lrc(hit["syncedLyrics"])}
    if hit.get("instrumental"):
        return _instrumental()
    return _plain(hit["plainLyrics"])


# ---- BetterLyrics (TTML) ----------------------------------------------------------
# Mirror order adapted from Mochy Music (https://github.com/realidkroo/Mochy-Music, commit 3071023), GPL-3.0.

TT = "{http://www.w3.org/ns/ttml}"
TTM = "{http://www.w3.org/ns/ttml#metadata}"
ITUNES = "{http://music.apple.com/lyric-ttml-internal}"
TTML_TIME = re.compile(r"^(?:(\d+):)?(?:(\d+):)?(\d+(?:\.\d+)?)s?$")
TTML_MS = re.compile(r"^(\d+(?:\.\d+)?)ms$", re.I)
BETTERLYRICS_ENDPOINTS = (
    "https://api.betterlyrics.org/getLyrics",
    "https://lyrics-api.boidu.dev/getLyrics",
)


def ttml_ms(value):
    """TTML clock values: "27.395", "1:02.345", "0:01:02.345", "12.5s", "500ms" -> ms (None if unreadable)."""
    raw = (value or "").strip()
    if not raw:
        return None
    ms = TTML_MS.match(raw)
    if ms:
        return max(0, round(float(ms.group(1))))
    m = TTML_TIME.match(raw)
    if not m:
        return None
    a, b, sec = m.groups()
    hours, minutes = (int(a), int(b)) if b is not None else (0, int(a or 0))
    return round((hours * 3600 + minutes * 60 + float(sec)) * 1000)


def _ttml_end(el, start):
    end = ttml_ms(el.get("end"))
    if end is not None:
        return end
    dur = ttml_ms(el.get("dur"))
    return start + dur if start is not None and dur is not None else None


def _ttml_role(el) -> str:
    return (el.get(TTM + "role") or el.get("role") or "").strip().lower()


def _ttml_plain(el) -> str:
    """Plain text inside an XML element, skipping inline translation/romanization spans."""
    parts = [el.text or ""]
    for child in el:
        if child.tag == TT + "span" and _ttml_role(child) in ("x-translation", "x-roman"):
            parts.append(child.tail or "")
            continue
        parts.append(_ttml_plain(child))
        parts.append(child.tail or "")
    return " ".join("".join(parts).split())


def _ttml_words(el) -> list[dict]:
    """The timed leaf words inside a <p>, an x-bg <span>, or a transliteration's <text>: each
    span is a word or a syllable; the text between spans (a space) belongs to the word before it."""
    words = []
    for span in el:
        if span.tag != TT + "span":
            continue
        role = _ttml_role(span)
        if role in ("x-translation", "x-roman", "x-bg") or any(c.tag == TT + "span" for c in span):
            if span.tail and words:
                words[-1]["text"] += " " if not span.tail.strip() else span.tail
            continue
        start = ttml_ms(span.get("begin"))
        end = _ttml_end(span, start)
        if start is not None and span.text:
            words.append({"t": start, "d": max(0, (end if end is not None else start) - start),
                          "text": span.text})
        if span.tail and words:
            words[-1]["text"] += " " if not span.tail.strip() else span.tail
    if words:
        words[-1]["text"] = words[-1]["text"].rstrip()
    return words


def _ttml_paragraph(p, p_start, p_end, word_timed: bool):
    """Split a TTML <p> into main text/words, optional backing vocal dict, and inline translation.

    Handles both x-bg forms: a <span ttm:role="x-bg"> (or nested span) holding child word spans,
    and a plain leaf <span ttm:role="x-bg"> holding text directly.
    """
    main_words: list[dict] = []
    bg_words: list[dict] = []
    main_plain: list[str] = [p.text or ""]
    bg_plain: list[str] = []
    bg_start = None
    bg_end = None
    inline_trans = ""

    for child in p:
        if child.tag != TT + "span":
            main_plain.append("".join(child.itertext()))
            if child.tail:
                main_plain.append(child.tail)
            continue
        role = _ttml_role(child)
        if role in ("x-translation", "x-roman"):
            if role == "x-translation" and not inline_trans:
                inline_trans = " ".join("".join(child.itertext()).split())
            if child.tail:
                main_plain.append(child.tail)
                if main_words:
                    main_words[-1]["text"] += " " if not child.tail.strip() else child.tail
            continue

        has_child_spans = any(c.tag == TT + "span" for c in child)
        if role == "x-bg" or has_child_spans:
            s_start = ttml_ms(child.get("begin"))
            s_end = _ttml_end(child, s_start)
            if s_start is not None:
                bg_start = s_start if bg_start is None else min(bg_start, s_start)
            if s_end is not None:
                bg_end = s_end if bg_end is None else max(bg_end, s_end)
            if has_child_spans:
                sub = _ttml_words(child)
                if sub:
                    sub_start = sub[0]["t"]
                    sub_end = max(w["t"] + w["d"] for w in sub)
                    if bg_start is None:
                        bg_start = sub_start
                    if bg_end is None:
                        bg_end = sub_end
                    if word_timed:
                        if bg_words and not bg_words[-1]["text"].endswith(" "):
                            bg_words[-1]["text"] += " "
                        bg_words += sub
                sub_text = _ttml_plain(child)
                if sub_text:
                    bg_plain.append(sub_text)
            else:
                leaf_text = _ttml_plain(child)
                if leaf_text:
                    bg_plain.append(leaf_text)
            if child.tail:
                main_plain.append(child.tail)
                if main_words and not main_words[-1]["text"].endswith(" "):
                    main_words[-1]["text"] += " " if not child.tail.strip() else child.tail
            continue

        # Regular main-line span
        start = ttml_ms(child.get("begin"))
        end = _ttml_end(child, start)
        if word_timed and start is not None and child.text:
            main_words.append({"t": start, "d": max(0, (end if end is not None else start) - start),
                               "text": child.text})
        main_plain.append(child.text or "")
        if child.tail:
            main_plain.append(child.tail)
            if main_words:
                main_words[-1]["text"] += " " if not child.tail.strip() else child.tail

    if main_words:
        main_words[-1]["text"] = main_words[-1]["text"].rstrip()
        if not main_words[-1]["text"]:
            main_words.pop()

    cleaned_bg_words = lyrics_plus.strip_backing_brackets_words(bg_words) if word_timed else []
    main_text = "".join(w["text"] for w in main_words).strip() if main_words else " ".join("".join(main_plain).split())
    if cleaned_bg_words:
        bg_text = lyrics_plus.strip_backing_brackets("".join(w["text"] for w in cleaned_bg_words))
    else:
        bg_text = lyrics_plus.strip_backing_brackets(" ".join(bg_plain))

    bg = None
    if bg_text:
        resolved_start = bg_start
        if resolved_start is None and cleaned_bg_words:
            resolved_start = cleaned_bg_words[0]["t"]
        if resolved_start is None:
            resolved_start = p_start
        resolved_end = bg_end
        if resolved_end is None and cleaned_bg_words:
            resolved_end = max(w["t"] + w["d"] for w in cleaned_bg_words)
        if resolved_end is None:
            resolved_end = p_end
        if resolved_start is not None:
            bg = {"t": resolved_start, "text": bg_text}
            if cleaned_bg_words:
                bg["words"] = cleaned_bg_words
            if resolved_end is not None:
                bg["end"] = resolved_end

    return main_text, main_words, bg, inline_trans


def parse_ttml(ttml: str):
    """{"synced", "lines"} from Apple-style TTML (timed by word, by line, or not at all), with the
    romanization, translation, duet voice and separate backing vocal of each line where present."""
    root = ET.fromstring(ttml)
    timing = (root.get(ITUNES + "timing") or "").lower()
    word_timed = timing == "word" or timing == ""
    extra = {}  # itunes:key of a line -> {"roman": ..., "trans": ...}
    for tl in root.iter(ITUNES + "transliteration"):
        for text in tl.iter(ITUNES + "text"):
            words = _ttml_words(text)
            line = "".join(w["text"] for w in words) if words else "".join(text.itertext())
            extra.setdefault(text.get("for"), {})["roman"] = " ".join(line.split())
        break  # one script is enough
    for tr in root.iter(ITUNES + "translation"):
        for text in tr.iter(ITUNES + "text"):
            extra.setdefault(text.get("for"), {})["trans"] = " ".join("".join(text.itertext()).split())
        break
    # who sings each line (ttm:agent, on the line or on the part around it): "v1", "v2", …; a
    # group of them (all singing together) is GROUP_VOICE
    groups = {a.get(XML_ID) for a in root.iter(TTM + "agent") if (a.get("type") or "").lower() == "group"}
    part_voice = {p: div.get(TTM + "agent") for div in root.iter(TT + "div") for p in div.iter(TT + "p")}
    lines = []
    for p in root.iter(TT + "p"):
        p_start = ttml_ms(p.get("begin"))
        p_end = _ttml_end(p, p_start)
        text, words, bg, inline_trans = _ttml_paragraph(p, p_start, p_end, word_timed)
        if not text and bg is None:
            continue
        start = p_start
        if start is None and words:
            start = words[0]["t"]
        if start is None and bg is not None:
            start = bg["t"]
        line = {"t": start if start is not None else 0, "text": text.strip()}
        if words:
            line["words"] = words
        if bg is not None:
            line["bg"] = bg
        else:
            split = lyrics_plus.split_inline_backing_vocal(line)
            if split is not line and split.get("bg") and p_end is not None and "end" not in split["bg"]:
                split["bg"] = {**split["bg"], "end": p_end}
            line = split
        voice = (p.get(TTM + "agent") or part_voice.get(p) or "").strip()
        if voice:
            line["voice"] = GROUP_VOICE if voice in groups else voice
        meta = {k: v for k, v in extra.get(p.get(ITUNES + "key"), {}).items() if v}
        if inline_trans and "trans" not in meta and line["text"] and inline_trans != line["text"]:
            meta["trans"] = inline_trans
        line.update(meta)
        lines.append(line)
    synced = timing != "none" and any(l["t"] for l in lines)
    if synced:
        lines.sort(key=lambda l: l["t"])
    return {"synced": synced, "lines": lines}


def fetch_betterlyrics(track: dict):
    params = {"s": track["name"], "a": matching.first_artist(track["artists"])}
    dur = round(track.get("durationMs", 0) / 1000)
    if dur > 0:
        params["d"] = dur
    if track.get("album"):
        params["al"] = track["album"]

    def _parse(found: dict):
        ttml = found.get("ttml") or ""
        if not ttml.strip():
            return None
        try:
            data = parse_ttml(ttml)
        except ET.ParseError as e:
            raise ValueError(f"BetterLyrics sent unreadable TTML: {e}") from e
        return data if data["lines"] else None

    return lyrics_plus.get_json_from_mirrors(
        BETTERLYRICS_ENDPOINTS,
        params,
        _parse,
        headers={**HEADERS, "Accept": "application/json"},
        timeout=10,
        miss_codes=(404, 204, 401),
    )


# ---- KuGou (KRC) ------------------------------------------------------------------

KRC_KEY = bytes((64, 71, 97, 119, 94, 50, 116, 71, 81, 54, 49, 45, 206, 210, 110, 105))
KRC_LINE = re.compile(r"^\[(\d+),(\d+)\](.*)$")
KRC_WORD = re.compile(r"<(\d+),(\d+),\d+>([^<]*)")
# credits at the top of KuGou lyrics: "Lyrics by：…", "作词：…"
KUGOU_CREDIT = re.compile(r"[：]|^\s*(?:lyrics|music|composed|produced|arranged|written)\s+by\b", re.I)


def decode_krc(content: str) -> str:
    """KuGou's KRC files: base64 of "krc1" and zlib data XOR-ed with a fixed key."""
    raw = base64.b64decode(content)
    if raw[:4] != b"krc1":
        raise ValueError("not a KRC file")
    return zlib.decompress(bytes(b ^ KRC_KEY[i % 16] for i, b in enumerate(raw[4:]))).decode("utf-8", "replace")


def parse_krc(text: str, track: dict | None = None):
    """{"synced", "lines"} from a decoded KRC: "[start,length]<offset,length,0>word…" per line,
    each word's offset counted from the start of its line."""
    lines = []
    title = matching.normalize((track or {}).get("name", ""))
    for raw in text.splitlines():
        m = KRC_LINE.match(raw.strip())
        if not m:
            continue
        start = int(m.group(1))
        words = [{"t": start + int(o), "d": int(d), "text": w} for o, d, w in KRC_WORD.findall(m.group(3)) if w]
        if not words:
            continue
        line = take_cn_voice({"t": start, "text": "".join(w["text"] for w in words).strip(), "words": words})
        line_text = line["text"]
        if not line_text or KUGOU_CREDIT.search(line_text):
            continue
        if not lines and title and " - " in line_text and title in matching.normalize(line_text):
            continue  # "Title - Artist" before the song starts
        line["words"][-1] = {**line["words"][-1], "text": line["words"][-1]["text"].rstrip()}
        lines.append(line)
    lines.sort(key=lambda l: l["t"])
    return {"synced": bool(lines), "lines": lines}


def fetch_kugou(track: dict):
    # KuGou's song search answers over plain http only; it gets the song and the artist, nothing else
    found = _get_json("http://mobilecdn.kugou.com/api/v3/search/song?" + urllib.parse.urlencode(
        {"format": "json", "keyword": matching.search_query(track), "page": 1, "pagesize": 10})) or {}
    songs = (found.get("data") or {}).get("info") or []
    candidates = [{"id": s["hash"], "name": s.get("songname", ""), "artists": s.get("singername", ""),
                   "durationMs": int(s.get("duration") or 0) * 1000} for s in songs if s.get("hash")]
    ranked = [c for c in matching.rank(track, candidates) if c["match"]["score"] >= matching.MINIMUM]
    for song in ranked[:2]:
        found = _get_json("https://krcs.kugou.com/search?" + urllib.parse.urlencode(
            {"ver": 1, "man": "yes", "client": "mobi", "keyword": f"{song['artists']} - {song['name']}",
             "duration": song["durationMs"], "hash": song["id"]})) or {}
        for cand in (found.get("candidates") or [])[:2]:
            data = _get_json("https://lyrics.kugou.com/download?" + urllib.parse.urlencode(
                {"ver": 1, "client": "pc", "id": cand.get("id"), "accesskey": cand.get("accesskey"),
                 "fmt": "krc", "charset": "utf8"})) or {}
            try:
                parsed = parse_krc(decode_krc(data.get("content") or ""), track)
            except (ValueError, zlib.error):
                continue
            if parsed["lines"]:
                return parsed
    return None


# ---- YouTube Music ---------------------------------------------------------------

# Timed lyrics are only served to the Android app; the web client gets plain text.
ANDROID_VERSION = "7.21.50"


def _ytm_lyrics_id(video_id: str) -> str:
    resp = ytmusic._post("next", {"videoId": video_id, "isAudioOnly": True})
    tabs = ytmusic._get(resp, "contents", "singleColumnMusicWatchNextResultsRenderer", "tabbedRenderer",
                        "watchNextTabbedResultsRenderer", "tabs") or []
    for tab in tabs:
        browse_id = ytmusic._get(tab, "tabRenderer", "endpoint", "browseEndpoint", "browseId") or ""
        if browse_id.startswith("MPLY"):
            return browse_id
    return ""


def _ytm_timed(browse_id: str):
    hl, gl = ytmusic.region()
    body = {"context": {"client": {"clientName": "ANDROID_MUSIC", "clientVersion": ANDROID_VERSION,
                                   "androidSdkVersion": 30, "hl": hl, "gl": gl}},
            "browseId": browse_id}
    headers = {"Content-Type": "application/json",
               "User-Agent": f"com.google.android.apps.youtube.music/{ANDROID_VERSION} (Linux; U; Android 11) gzip"}
    resp = _get_json("https://music.youtube.com/youtubei/v1/browse?prettyPrint=false",
                     headers=headers, data=json.dumps(body).encode(), timeout=12) or {}
    data = ytmusic._get(resp, "contents", "elementRenderer", "newElement", "type", "componentType", "model",
                        "timedLyricsModel", "lyricsData", "timedLyricsData") or []
    lines = []
    for item in data:
        start = ytmusic._get(item, "cueRange", "startTimeMilliseconds")
        if start is not None:
            lines.append({"t": int(start), "text": (item.get("lyricLine") or "").strip()})
    return lines


def _ytm_plain(browse_id: str) -> str:
    resp = ytmusic._post("browse", {"browseId": browse_id})
    shelf = ytmusic._get(resp, "contents", "sectionListRenderer", "contents", 0, "musicDescriptionShelfRenderer")
    return ytmusic._text((shelf or {}).get("description"))


def fetch_ytmusic(track: dict):
    video_id = track.get("videoId")
    if not video_id:
        return None
    browse_id = _ytm_lyrics_id(video_id)
    if not browse_id:
        return None
    try:
        lines = _ytm_timed(browse_id)
    except (OSError, ValueError):
        lines = []
    if lines:
        return {"synced": True, "lines": sorted(lines, key=lambda l: l["t"])}
    text = _ytm_plain(browse_id)
    return _plain(text) if text.strip() else None


# ---- NetEase Cloud Music ---------------------------------------------------------

NETEASE_HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://music.163.com/"}
# "作词 : …", "作曲 : …", "编曲 : …" credit lines at the top of NetEase LRC files
CREDIT_RE = re.compile(r"^[　-鿿\s]{1,12}[:：]")
PURE_MUSIC = "纯音乐"
# YRC, NetEase's lyrics timed per word: "[line start,length](word start,length,0)word ..."
# (credits come as JSON lines, which do not match)
YRC_LINE = re.compile(r"^\[(\d+),(\d+)\](.*)$")
YRC_WORD = re.compile(r"\((\d+),(\d+),\d+\)")


def parse_yrc(text: str) -> list[dict]:
    """Lines timed per word, {"t", "text", "words": [{"t", "d", "text"}]}, from NetEase's YRC.
    A word keeps the space after it, so the words join up to the line."""
    lines = []
    for raw in text.splitlines():
        m = YRC_LINE.match(raw.strip())
        if not m:
            continue
        body = m[3]
        marks = list(YRC_WORD.finditer(body))
        words = []
        for i, mark in enumerate(marks):
            stop = marks[i + 1].start() if i + 1 < len(marks) else len(body)
            if body[mark.end():stop]:
                words.append({"t": int(mark[1]), "d": int(mark[2]), "text": body[mark.end():stop]})
        if not words:
            continue
        words[0] = {**words[0], "text": words[0]["text"].lstrip()}
        words[-1] = {**words[-1], "text": words[-1]["text"].rstrip()}
        line = take_cn_voice({"t": int(m[1]), "text": "".join(w["text"] for w in words),
                              "words": [w for w in words if w["text"]]})
        if line["text"] and not CREDIT_RE.match(line["text"]):
            lines.append(line)
    lines.sort(key=lambda l: l["t"])
    return lines


def fetch_netease(track: dict):
    query = matching.search_query(track)
    found = _get_json("https://music.163.com/api/search/get", NETEASE_HEADERS,
                      urllib.parse.urlencode({"s": query, "type": 1, "limit": 10}).encode()) or {}
    songs = (found.get("result") or {}).get("songs") or []
    candidates = [{"id": str(s["id"]), "name": s.get("name", ""),
                   "artists": ", ".join(a.get("name", "") for a in s.get("artists") or []),
                   "durationMs": s.get("duration", 0), "album": (s.get("album") or {}).get("name", "")}
                  for s in songs if s.get("id")]
    ranked = [c for c in matching.rank(track, candidates) if c["match"]["score"] >= matching.MINIMUM]
    for cand in ranked[:3]:
        # lv: LRC, yv: YRC (timed per word, where NetEase has it)
        data = _get_json(f"https://music.163.com/api/song/lyric/v1?id={cand['id']}&lv=-1&tv=-1&yv=-1",
                         NETEASE_HEADERS) or {}
        text = (data.get("lrc") or {}).get("lyric") or ""
        if PURE_MUSIC in text[:200]:
            return _instrumental()
        timed = parse_yrc((data.get("yrc") or {}).get("lyric") or "")
        if timed:
            return {"synced": True, "lines": timed}
        lines = [l for l in map(take_cn_voice, parse_lrc(text)) if not CREDIT_RE.match(l["text"])]
        if lines:
            return {"synced": True, "lines": lines}
        if text.strip() and not LRC_LINE.search(text):
            return _plain(text)
    return None


# ---- romanization and translation ----------------------------------------------------
# Shown under each line when Settings → Lyrics asks for it. A romanization comes with the
# lyrics from BetterLyrics; Korean is romanized here as well (Hangul spells its sounds, so
# no dictionary is needed). Translations: BetterLyrics' English ones, or (only when switched
# on) Google Translate into the interface language, which gets the text of the lyrics.

EXTRAS = ("off", "roman", "trans")
HANGUL = re.compile("[가-힣]")
KO_INITIAL = ("g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h")
KO_VOWEL = ("a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi",
            "yu", "eu", "ui", "i")
KO_FINAL = ("", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "p", "l", "m", "p", "p", "t", "t",
            "ng", "t", "t", "k", "t", "p", "t")
# a final consonant before a syllable that starts with a vowel is sounded at its start (liaison)
KO_CARRY = {1: "g", 2: "kk", 4: "n", 7: "d", 8: "r", 16: "m", 17: "b", 19: "s", 20: "ss", 22: "j", 23: "ch",
            24: "k", 25: "t", 26: "p", 27: ""}
# finals that sound like k, t or p turn nasal before ㄴ or ㅁ (감사합니다: gamsahamnida)
KO_K, KO_T, KO_P = {1, 2, 3, 9, 24}, {7, 19, 20, 22, 23, 25, 27}, {14, 17, 18, 26}
KO_NASAL_NEXT = {2, 6}  # initial ㄴ, ㅁ
KO_SILENT, KO_RIEUL_INITIAL, KO_RIEUL_FINAL, KO_NIEUN_FINAL = 11, 5, 8, 4


def _syllable(ch):
    code = ord(ch) - 0xAC00
    return (code // 588, (code % 588) // 28, code % 28) if 0 <= code <= 11171 else None


def romanize_korean(text: str) -> str:
    """Revised Romanization of the Hangul in `text` (anything else is kept), with liaison and the
    common sound changes between syllables."""
    out, carried = [], None  # carried: how the next syllable starts, decided by the one before
    for i, ch in enumerate(text):
        syl = _syllable(ch)
        if syl is None:
            out.append(ch)
            carried = None
            continue
        initial, vowel, final = syl
        start = KO_INITIAL[initial] if carried is None else carried
        carried = None
        nxt = _syllable(text[i + 1]) if i + 1 < len(text) else None
        end = KO_FINAL[final]
        if nxt and final:
            n = nxt[0]
            if n == KO_SILENT and final in KO_CARRY:
                end, carried = "", KO_CARRY[final]
            elif ((final == KO_NIEUN_FINAL and n == KO_RIEUL_INITIAL)
                  or (final == KO_RIEUL_FINAL and n in (KO_RIEUL_INITIAL, 2))):
                end, carried = "l", "l"  # 신라 silla, 설날 seollal
            elif n in KO_NASAL_NEXT:
                end = "ng" if final in KO_K else "n" if final in KO_T else "m" if final in KO_P else end
        out.append(start + KO_VOWEL[vowel] + end)
    return "".join(out)


TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single"
TRANSLATE_CHUNK = 4000  # characters per request


def translate_lines(texts: list[str], target: str) -> list[str]:
    """Each text in `target` ("en", "id", …) by Google Translate; a text already in that language
    comes back empty. Lines go in a few requests, one line of text per lyric line."""
    out, chunk, size = [], [], 0
    chunks = []
    for t in texts:
        if chunk and size + len(t) + 1 > TRANSLATE_CHUNK:
            chunks.append(chunk)
            chunk, size = [], 0
        chunk.append(t.replace("\n", " "))
        size += len(t) + 1
    if chunk:
        chunks.append(chunk)
    for part in chunks:
        url = TRANSLATE_URL + "?" + urllib.parse.urlencode({"client": "gtx", "sl": "auto", "tl": target, "dt": "t"})
        data = _get_json(url, {**HEADERS, "Content-Type": "application/x-www-form-urlencoded;charset=utf-8"},
                         urllib.parse.urlencode({"q": "\n".join(part)}).encode()) or []
        if len(data) > 2 and data[2] == target:  # the song is already in that language
            out += [""] * len(part)
            continue
        joined = "".join(seg[0] for seg in (data[0] if data else None) or [] if seg and seg[0])
        got = joined.split("\n")
        if len(got) != len(part):
            raise ValueError("the translation did not keep the lines apart")
        out += [g.strip() for g in got]
    return out


def fetch_lyrics_plus(track: dict):
    return lyrics_plus.fetch_lyrics_plus(track, parse_ttml_fn=parse_ttml)


FETCHERS = {"betterlyrics": fetch_betterlyrics, "lyricsplus": fetch_lyrics_plus, "lrclib": fetch_lrclib,
            "kugou": fetch_kugou, "qqmusic": fetch_qqmusic, "ytmusic": fetch_ytmusic, "netease": fetch_netease}


def _timed_per_word(data: dict | None) -> bool:
    return bool(data and data.get("synced")
                and any(l.get("words") or (l.get("bg") or {}).get("words") for l in data.get("lines", [])))


def fetch_lyrics(track: dict, source: str = "auto"):
    """{"synced", "lines", "source"}; lines is empty when the source has nothing."""
    if source != "auto":
        found = FETCHERS[source](track)
        return {**(found or {"synced": False, "lines": []}), "source": source}
    synced, plain, failure = None, None, None
    for name in AUTO_ORDER:
        if synced and name not in WORD_SOURCES:
            continue
        try:
            found = FETCHERS[name](track)
        except (OSError, ValueError) as e:  # one source down: try the next one
            failure = e
            continue
        if found and found["synced"]:
            if _timed_per_word(found):
                return {**found, "source": name}
            synced = synced or {**found, "source": name}
        elif found and found["lines"] and not plain:
            plain = {**found, "source": name}
    if synced or plain:
        return synced or plain
    if failure:
        raise failure
    return {"synced": False, "lines": [], "source": ""}


class Lyrics(QObject):
    changed = Signal()
    currentChanged = Signal()
    positionChanged = Signal()
    sourceChanged = Signal()
    extraChanged = Signal()
    offsetChanged = Signal()

    def __init__(self, player, worker, settings, downloads=None, parent=None):
        super().__init__(parent)
        self.downloads = downloads  # lyrics saved with downloaded songs, used without internet
        self.player = player
        self.worker = worker
        self.settings = settings
        self._source = settings["lyrics_source"] if settings["lyrics_source"] in SOURCES else "auto"
        self._cache = BoundedCache(LYRICS_CACHE_LIMIT)  # (uri, source) -> result, recent songs only
        self._key = ("", "")
        self._raw = []    # the lines as the source gave them
        self._lines = []  # the same, with "sub" (romanization or translation) where asked for
        self._extra = settings["lyrics_extra"] if settings["lyrics_extra"] in EXTRAS else "off"
        # (uri, source, language, lines) -> [translated line, …] ([] while it runs), recent songs only
        self._translations = BoundedCache(LYRICS_CACHE_LIMIT)
        self._times = []
        self._synced = False
        self._status = "idle"
        self._from = ""
        self._offline = False  # the lyrics shown are the ones saved with a downloaded song
        self._current = -1
        self._offsets = self._load_offsets()
        self._offset = 0
        player.trackChanged.connect(self._on_track)
        player.positionChanged.connect(self._on_position)

    @staticmethod
    def _load_offsets() -> dict[str, int]:
        data = read_json(OFFSET_FILE)
        if not isinstance(data, dict):
            return {}
        return {str(k): int(v) for k, v in data.items() if isinstance(k, str) and isinstance(v, (int, float))}

    def _save_offsets(self):
        try:
            write_private(OFFSET_FILE, self._offsets)
        except OSError:
            pass

    @Property(int, notify=offsetChanged)
    def offset(self):
        return self._offset

    @Property(int, notify=positionChanged)
    def position(self):
        return self.player.position + self._offset + LYRIC_LEAD_MS

    @Slot(int)
    def setOffset(self, ms):
        val = max(-30000, min(30000, int(ms)))
        uri = (self.player.state.get("uri") or "") if hasattr(self.player, "state") else ""
        if uri:
            if val == 0:
                self._offsets.pop(uri, None)
            else:
                self._offsets[uri] = val
            self._save_offsets()
        if val != self._offset:
            self._offset = val
            self.offsetChanged.emit()
        self._on_position()

    @Slot(int)
    def adjustOffset(self, delta_ms):
        self.setOffset(self._offset + int(delta_ms))

    @Slot()
    def resetOffset(self):
        self.setOffset(0)

    @Property("QVariantList", notify=changed)
    def lines(self):
        return self._lines

    @Property(bool, notify=changed)
    def synced(self):
        return self._synced

    @Property(str, notify=changed)
    def status(self):
        return self._status  # idle | loading | ready | none | error

    @Property(int, notify=currentChanged)
    def current(self):
        return self._current

    @Property("QVariantList", constant=True)
    def sources(self):
        """[{key, name}]; the "auto" name is translated in QML."""
        return [{"key": k, "name": SOURCE_NAMES.get(k, "")} for k in SOURCES]

    @Property(str, notify=sourceChanged)
    def source(self):
        return self._source

    @source.setter
    def source(self, value):
        if value in SOURCES and value != self._source:
            self._source = value
            self.settings["lyrics_source"] = value
            self.sourceChanged.emit()
            self._on_track()

    @Property(str, notify=changed)
    def sourceName(self):
        """Name of the source the shown lyrics came from (empty when nothing is shown)."""
        return SOURCE_NAMES.get(self._from, "")

    @Property(bool, notify=changed)
    def offline(self):
        """The lyrics shown were saved with the downloaded song (no internet needed)."""
        return self._offline

    # ---- under each line: romanization or translation -----------------------------------

    @Property(str, notify=extraChanged)
    def extra(self):
        """What is shown under each line: "off", "roman" or "trans"."""
        return self._extra

    @extra.setter
    def extra(self, value):
        if value in EXTRAS and value != self._extra:
            self._extra = value
            self.settings["lyrics_extra"] = value
            self.extraChanged.emit()
            self._decorate()

    @Property(bool, notify=extraChanged)
    def onlineTranslation(self):
        """Translate with Google Translate (the lyrics' text goes to Google)."""
        return bool(self.settings["lyrics_translate_online"])

    @onlineTranslation.setter
    def onlineTranslation(self, on):
        if bool(on) != self.onlineTranslation:
            self.settings["lyrics_translate_online"] = bool(on)
            self.extraChanged.emit()
            self._decorate()

    @Property(bool, notify=changed)
    def hasExtra(self):
        """Some line shows a romanization or a translation."""
        return any(l.get("sub") for l in self._lines)

    @Slot()
    def refreshExtra(self):
        """The interface language changed: translations follow it."""
        self._decorate()

    def recent(self) -> list[tuple[str, dict]]:
        """(uri, lyrics) of the songs whose lyrics were found lately, newest first (Search →
        Lyrics looks through them too)."""
        return [(key[0], data) for key, data in self._cache.items()]

    def clear_cache(self):
        """Forget lyrics and translations found earlier (Settings → Clear cache); the lyrics shown
        now stay on screen."""
        self._cache.clear()
        self._translations.clear()

    def _subs(self) -> list[str]:
        lines = self._raw
        if not lines:  # still loading: nothing to romanize or translate yet
            return []
        if self._extra == "roman":
            return [l.get("roman") or (romanize_korean(l["text"]) if HANGUL.search(l["text"]) else "")
                    for l in lines]
        if self._extra != "trans":
            return []
        given = [l.get("trans", "") for l in lines]  # BetterLyrics: English
        target = i18n.language()
        if not self.onlineTranslation or (target == "en" and any(given)):
            return given
        key = (*self._key, target, len(lines))
        if key not in self._translations:
            self._translations[key] = []
            texts = [l["text"] for l in lines]

            def done(found, key=key):
                self._translations[key] = found
                if key[:2] == self._key and len(found) == len(self._raw):
                    self._decorate()

            def failed(_e, key=key):
                self._translations.pop(key, None)  # tried again with the next song or setting change

            self.worker.run(lambda: translate_lines(texts, target), done, failed)
        return self._translations[key] or given

    def _decorate(self):
        subs = self._subs()
        self._lines = [({**l, "sub": s} if s and s.strip() != l["text"].strip() else l)
                       for l, s in zip(self._raw, subs)] if subs else list(self._raw)
        self.changed.emit()

    def _set(self, key, data, status):
        if key != self._key:
            return
        self._synced = data.get("synced", False)
        lines = with_duet_sides(data.get("lines", []))
        self._raw = with_line_ends(lines) if self._synced else lines
        self._times = [l["t"] for l in self._raw]
        self._from = data.get("source", "") if self._raw else ""
        self._offline = bool(data.get("offline")) and bool(self._raw)
        self._status = status if self._raw or status != "ready" else "none"
        self._current = -1
        self._decorate()
        self._on_position()

    def _on_track(self):
        st = self.player.state
        uri = st.get("uri", "")
        new_offset = int(self._offsets.get(uri, 0)) if uri else 0
        if new_offset != self._offset:
            self._offset = new_offset
            self.offsetChanged.emit()
        key = (uri, self._source)
        if key == self._key and self._status == "loading":
            return  # already being looked up
        self._key = key
        if not uri:
            self._set(key, {}, "idle")
            return
        if key in self._cache:
            self._set(key, self._cache[key], "ready")
            return
        saved = self.downloads.lyrics_for(uri) if self.downloads is not None else None
        downloaded = bool(saved)  # found online when the song was downloaded (not the user's own .lrc)
        files = getattr(self, "localfiles", None)
        if not saved and files is not None and uri.startswith("local:file:"):
            saved = files.lyrics_for(uri)  # an .lrc file next to the song
        if saved:
            saved["offline"] = True
        if saved and self._source in ("auto", saved.get("source")):
            self._set(key, saved, "ready")
            if self._source != "auto" or not downloaded or not saved.get("synced") or _timed_per_word(saved):
                self._cache[key] = saved
                return
            # timed only per line: shown now, and replaced if a source has the words timed
        else:
            self._set(key, {}, "loading")
        track = dict(st)
        if uri.startswith("yt:track:"):
            track["videoId"] = uri.split(":", 2)[2]
        else:  # e.g. an imported Spotify track, played through its YouTube Music match
            track["videoId"] = (self.player.resolver.cached(uri) or {}).get("v", "")
        source = self._source

        def done(data):
            if saved and not _timed_per_word(data):  # nothing better than what was saved
                data = saved
            self._cache[key] = data
            self._set(key, data, "ready")
        def failed(e):  # offline: the lyrics saved with the download, from another source, still help
            if saved:
                self._set(key, saved, "ready")
            else:
                self._set(key, {}, "error")
        self.worker.run(lambda: fetch_lyrics(track, source), done, failed)

    def _on_position(self):
        if self._synced:
            idx = bisect.bisect_right(self._times, self.position) - 1
            if idx != self._current:
                self._current = idx
                self.currentChanged.emit()
        self.positionChanged.emit()
