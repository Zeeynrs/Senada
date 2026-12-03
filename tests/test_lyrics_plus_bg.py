"""Tests for LyricsPlus, BetterLyrics mirror fallback, and separate backing vocal lines
(run: python3 -m unittest tests/test_lyrics_plus_bg.py)."""

import io
import json
import os
import subprocess
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

try:
    from PySide6.QtCore import QCoreApplication, QObject, Signal

    from senada import lyric_search, lyrics, lyrics_plus, remote
    APP = QCoreApplication.instance() or QCoreApplication([])
except ImportError:  # PySide6 not installed
    lyrics = None


# Trimmed from a real LyricsPlus v2 response for "APT." (ROSÉ, Bruno Mars)
REAL_LYRICSPLUS_FIXTURE = {
    "type": "Word",
    "metadata": {
        "source": "Apple",
        "title": "APT.",
        "artist": "ROSÉ, Bruno Mars",
        "album": "APT. - Single",
        "agents": {
            "v1": {"type": "person", "name": "", "alias": "v1"},
            "v1000": {"type": "group", "name": "", "alias": "v1000"},
            "v2": {"type": "person", "name": "", "alias": "v2"},
        },
        "language": "en",
    },
    "lyrics": [
        {
            "time": 11485,
            "duration": 1499,
            "text": "Uh, uh-huh, uh-huh",
            "syllabus": [
                {"time": 11485, "duration": 277, "text": "Uh, "},
                {"time": 12115, "duration": 216, "text": "uh-"},
                {"time": 12331, "duration": 197, "text": "huh, "},
                {"time": 12528, "duration": 211, "text": "uh-"},
                {"time": 12739, "duration": 245, "text": "huh"},
            ],
            "element": {"key": "L4", "singer": "v1", "songPartIndex": 0},
        },
        {
            "time": 22929,
            "duration": 2957,
            "text": "I'm tryna kiss your lips for real (Uh-huh, uh-huh)",
            "syllabus": [
                {"time": 22929, "duration": 248, "text": "I'm "},
                {"time": 23177, "duration": 344, "text": "tryna "},
                {"time": 23521, "duration": 208, "text": "kiss "},
                {"time": 23729, "duration": 232, "text": "your "},
                {"time": 23961, "duration": 216, "text": "lips "},
                {"time": 24177, "duration": 243, "text": "for "},
                {"time": 24420, "duration": 415, "text": "real "},
                {"time": 24955, "duration": 230, "text": "(Uh-", "isBackground": True},
                {"time": 25185, "duration": 217, "text": "huh, ", "isBackground": True},
                {"time": 25402, "duration": 217, "text": "uh-", "isBackground": True},
                {"time": 25619, "duration": 267, "text": "huh)", "isBackground": True},
            ],
            "element": {"key": "L11", "singer": "v1", "songPartIndex": 1},
        },
        {
            "time": 57787,
            "duration": 3264,
            "text": "It's whatever, it's whatever, it's whatever you like",
            "syllabus": [
                {"time": 57787, "duration": 239, "text": "It's "},
                {"time": 58026, "duration": 261, "text": "what"},
                {"time": 58287, "duration": 321, "text": "ever, "},
                {"time": 58608, "duration": 218, "text": "it's "},
                {"time": 58826, "duration": 264, "text": "what"},
                {"time": 59090, "duration": 318, "text": "ever, "},
                {"time": 59408, "duration": 186, "text": "it's "},
                {"time": 59594, "duration": 235, "text": "what"},
                {"time": 59829, "duration": 210, "text": "e"},
                {"time": 60039, "duration": 137, "text": "ver "},
                {"time": 60176, "duration": 250, "text": "you "},
                {"time": 60426, "duration": 625, "text": "like"},
            ],
            "element": {"key": "L28", "singer": "v2", "songPartIndex": 4},
        },
        {
            "time": 69885,
            "duration": 1222,
            "text": "Oh, oh, oh",
            "syllabus": [
                {"time": 69885, "duration": 196, "text": "Oh, "},
                {"time": 70081, "duration": 301, "text": "oh, "},
                {"time": 70531, "duration": 576, "text": "oh"},
            ],
            "element": {"key": "L32", "singer": "v1000", "songPartIndex": 4},
        },
    ],
}


# Trimmed from a real LyricsPlus v2 response for "晴天" (周杰伦, QQ Music source)
REAL_QINGTIAN_FIXTURE = {
    "type": "Word",
    "metadata": {
        "source": "QQ Music",
        "songWriters": [],
        "leadingSilence": "0.000",
        "agents": {
            "voice1": {"type": "person", "name": "合声编写", "alias": "v1"},
            "voice2": {"type": "person", "name": "贝斯", "alias": "v2"},
            "voice3": {"type": "person", "name": "鼓", "alias": "v3"},
            "voice4": {"type": "person", "name": "录音助理", "alias": "v4"},
            "voice5": {"type": "person", "name": "录音工程", "alias": "v5"},
            "voice6": {"type": "person", "name": "混音工程", "alias": "v6"},
        },
    },
    "lyrics": [
        {
            "time": 14905,
            "duration": 843,
            "text": "周杰伦",
            "syllabus": [
                {"time": 14905, "duration": 281, "text": "周"},
                {"time": 15186, "duration": 281, "text": "杰"},
                {"time": 15467, "duration": 281, "text": "伦"},
            ],
            "element": {"key": "", "singer": "v1", "songPartIndex": 0},
        },
        {
            "time": 19125,
            "duration": 1125,
            "text": "陈任佑",
            "syllabus": [
                {"time": 19125, "duration": 375, "text": "陈"},
                {"time": 19500, "duration": 375, "text": "任"},
                {"time": 19875, "duration": 375, "text": "佑"},
            ],
            "element": {"key": "", "singer": "v2", "songPartIndex": 0},
        },
        {
            "time": 21154,
            "duration": 1356,
            "text": "陈柏州",
            "syllabus": [
                {"time": 21154, "duration": 452, "text": "陈"},
                {"time": 21606, "duration": 452, "text": "柏"},
                {"time": 22058, "duration": 452, "text": "州"},
            ],
            "element": {"key": "", "singer": "v3", "songPartIndex": 0},
        },
        {
            "time": 23915,
            "duration": 843,
            "text": "刘勇志",
            "syllabus": [
                {"time": 23915, "duration": 281, "text": "刘"},
                {"time": 24196, "duration": 281, "text": "勇"},
                {"time": 24477, "duration": 281, "text": "志"},
            ],
            "element": {"key": "", "singer": "v4", "songPartIndex": 0},
        },
        {
            "time": 25625,
            "duration": 1384,
            "text": "杨瑞代（Alfa Studio）",
            "syllabus": [
                {"time": 25625, "duration": 173, "text": "杨"},
                {"time": 25798, "duration": 173, "text": "瑞"},
                {"time": 25971, "duration": 173, "text": "代"},
                {"time": 26144, "duration": 173, "text": "（"},
                {"time": 26317, "duration": 173, "text": "Alfa"},
                {"time": 26490, "duration": 173, "text": " "},
                {"time": 26663, "duration": 173, "text": "Studio"},
                {"time": 26836, "duration": 173, "text": "）"},
            ],
            "element": {"key": "", "singer": "v5", "songPartIndex": 0},
        },
        {
            "time": 27635,
            "duration": 1625,
            "text": "杨大纬（杨大纬录音工作室）",
            "syllabus": [
                {"time": 27635, "duration": 125, "text": "杨"},
                {"time": 27760, "duration": 125, "text": "大"},
                {"time": 27885, "duration": 125, "text": "纬"},
            ],
            "element": {"key": "", "singer": "v6", "songPartIndex": 0},
        },
        {
            "time": 29264,
            "duration": 3446,
            "text": "故事的小黄花",
            "syllabus": [
                {"time": 29264, "duration": 390, "text": "故"},
                {"time": 29654, "duration": 392, "text": "事"},
                {"time": 30046, "duration": 448, "text": "的"},
                {"time": 30494, "duration": 922, "text": "小"},
                {"time": 31416, "duration": 374, "text": "黄"},
                {"time": 31790, "duration": 504, "text": "花"},
            ],
            "element": {"key": "", "singer": "v6", "songPartIndex": 0},
        },
        {
            "time": 32710,
            "duration": 3537,
            "text": "从出生那年就飘着",
            "syllabus": [
                {"time": 32710, "duration": 452, "text": "从"},
                {"time": 33162, "duration": 380, "text": "出"},
                {"time": 33542, "duration": 537, "text": "生"},
                {"time": 34079, "duration": 482, "text": "那"},
                {"time": 34561, "duration": 183, "text": "年"},
                {"time": 34744, "duration": 271, "text": "就"},
                {"time": 35015, "duration": 392, "text": "飘"},
                {"time": 35407, "duration": 434, "text": "着"},
            ],
            "element": {"key": "", "singer": "v6", "songPartIndex": 0},
        },
        {
            "time": 36247,
            "duration": 3505,
            "text": "童年的荡秋千",
            "syllabus": [
                {"time": 36247, "duration": 456, "text": "童"},
                {"time": 36703, "duration": 425, "text": "年"},
                {"time": 37128, "duration": 440, "text": "的"},
                {"time": 37568, "duration": 856, "text": "荡"},
                {"time": 38424, "duration": 392, "text": "秋"},
                {"time": 38816, "duration": 535, "text": "千"},
            ],
            "element": {"key": "", "singer": "v6", "songPartIndex": 0},
        },
    ],
}


class _FakeResponse:
    def __init__(self, payload: str, status: int = 200):
        self._data = payload.encode("utf-8")
        self.status = status

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _http_error(url: str, code: int, msg: str = "error", body: bytes = b""):
    return urllib.error.HTTPError(url, code, msg, {}, io.BytesIO(body))


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class Registration(unittest.TestCase):
    def test_lyricsplus_is_registered_after_betterlyrics(self):
        self.assertIn("lyricsplus", lyrics.SOURCES)
        self.assertEqual(lyrics.AUTO_ORDER[0], "betterlyrics")
        self.assertEqual(lyrics.AUTO_ORDER[1], "lyricsplus")
        self.assertIn("lyricsplus", lyrics.WORD_SOURCES)
        self.assertEqual(lyrics.SOURCE_NAMES["lyricsplus"], "LyricsPlus")
        self.assertIn("lyricsplus", lyrics.FETCHERS)


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class LyricsPlusParsing(unittest.TestCase):
    def test_parses_real_fixture_words_voices_and_inline_bg(self):
        parsed = lyrics_plus.parse_lyrics_plus(REAL_LYRICSPLUS_FIXTURE)
        self.assertIsNotNone(parsed)
        self.assertTrue(parsed["synced"])
        lines = parsed["lines"]
        self.assertEqual(len(lines), 4)

        # Syllables merge into whole words joining up to the line text
        self.assertEqual(lines[0]["text"], "Uh, uh-huh, uh-huh")
        self.assertEqual([w["text"] for w in lines[0]["words"]], ["Uh, ", "uh-huh, ", "uh-huh"])
        self.assertEqual("".join(w["text"] for w in lines[0]["words"]), lines[0]["text"])

        # Row with inline isBackground syllables splits bg cleanly and strips brackets
        second = lines[1]
        self.assertEqual(second["text"], "I'm tryna kiss your lips for real")
        self.assertEqual("".join(w["text"] for w in second["words"]), second["text"])
        bg = second["bg"]
        self.assertEqual(bg["t"], 24955)
        self.assertEqual(bg["end"], 25886)
        self.assertEqual(bg["text"], "Uh-huh, uh-huh")
        self.assertEqual(bg["words"], [
            {"t": 24955, "d": 447, "text": "Uh-huh, "},
            {"t": 25402, "d": 484, "text": "uh-huh"},
        ])

        # Voices & duet layout
        self.assertEqual([l["voice"] for l in lines], ["v1", "v1", "v2", lyrics.GROUP_VOICE])
        sided = lyrics.with_duet_sides(lines)
        self.assertEqual([l["side"] for l in sided], ["start", "start", "end", "center"])

    def test_group_agent_from_metadata_maps_to_group_voice(self):
        data = {
            "type": "Line",
            "metadata": {
                "agents": {
                    "v1": {"type": "person", "alias": "v1"},
                    "v2": {"type": "person", "alias": "v2"},
                    "v3": {"type": "group", "alias": "v3"},
                },
            },
            "lyrics": [
                {"time": 1000, "duration": 1000, "text": "Lead 1", "element": {"singer": "v1"}},
                {"time": 2000, "duration": 1000, "text": "Lead 2", "element": {"singer": "v1"}},
                {"time": 3000, "duration": 1000, "text": "Other 1", "element": {"singer": "v2"}},
                {"time": 4000, "duration": 1000, "text": "Other 2", "element": {"singer": "v2"}},
                {"time": 5000, "duration": 1000, "text": "Chorus", "element": {"singer": "v3"}},
            ],
        }
        lines = lyrics_plus.parse_lyrics_plus(data)["lines"]
        self.assertEqual([l["voice"] for l in lines], ["v1", "v1", "v2", "v2", lyrics.GROUP_VOICE])
        self.assertEqual([l["side"] for l in lyrics.with_duet_sides(lines)],
                         ["start", "start", "end", "end", "center"])

    def test_qq_credit_agents_are_dropped_and_solo_song_gets_no_duet_sides(self):
        parsed = lyrics_plus.parse_lyrics_plus(REAL_QINGTIAN_FIXTURE)
        self.assertIsNotNone(parsed)
        lines = lyrics.with_duet_sides(parsed["lines"])
        self.assertEqual([l["text"] for l in lines], ["故事的小黄花", "从出生那年就飘着", "童年的荡秋千"])
        self.assertTrue(all("voice" not in l for l in lines))
        self.assertTrue(all("side" not in l for l in lines))
        self.assertTrue(all(l.get("words") for l in lines))

    def test_cn_singer_agent_names_map_to_duet_voices_and_apple_named_agents_stay(self):
        cn_duet = {
            "type": "Line",
            "metadata": {
                "source": "QQ Music",
                "agents": {
                    "voice1": {"type": "person", "name": "男", "alias": "v1"},
                    "voice2": {"type": "person", "name": "女", "alias": "v2"},
                    "voice3": {"type": "group", "name": "合", "alias": "v3"},
                },
            },
            "lyrics": [
                {"time": 1000, "duration": 1000, "text": "半夜睡不着觉", "element": {"singer": "v1"}},
                {"time": 2000, "duration": 1000, "text": "只好到屋顶", "element": {"singer": "v1"}},
                {"time": 3000, "duration": 1000, "text": "睡梦中被敲醒", "element": {"singer": "v2"}},
                {"time": 4000, "duration": 1000, "text": "我还是不确定", "element": {"singer": "v2"}},
                {"time": 5000, "duration": 1000, "text": "在屋顶唱着你的歌", "element": {"singer": "v3"}},
            ],
        }
        duet_lines = lyrics.with_duet_sides(lyrics_plus.parse_lyrics_plus(cn_duet)["lines"])
        self.assertEqual([l["voice"] for l in duet_lines], ["v1", "v1", "v2", "v2", lyrics.GROUP_VOICE])
        self.assertEqual([l["side"] for l in duet_lines], ["start", "start", "end", "end", "center"])

        apple_named = {
            "type": "Line",
            "metadata": {
                "source": "Apple",
                "agents": {"v1": {"type": "person", "name": "陳奕迅", "alias": "v1"}},
            },
            "lyrics": [
                {"time": 1000, "duration": 2000, "text": "攔路雨偏似雪花", "element": {"singer": "v1"}},
                {"time": 3000, "duration": 2000, "text": "這風褸我給你", "element": {"singer": "v1"}},
            ],
        }
        apple_lines = lyrics.with_duet_sides(lyrics_plus.parse_lyrics_plus(apple_named)["lines"])
        self.assertEqual([l["text"] for l in apple_lines], ["攔路雨偏似雪花", "這風褸我給你"])
        self.assertEqual([l["voice"] for l in apple_lines], ["v1", "v1"])
        self.assertTrue(all("side" not in l for l in apple_lines))

    def test_separate_backing_rows_attach_or_stand_alone(self):
        data = {
            "type": "Word",
            "lyrics": [
                # Leading backing-only row has no previous line -> kept as text "" with bg
                {
                    "time": 500,
                    "duration": 400,
                    "text": "(Intro ooh)",
                    "element": {"singer": "v2", "isBackground": True},
                    "syllabus": [{"time": 500, "duration": 400, "text": "(Intro ooh)"}],
                },
                {
                    "time": 1000,
                    "duration": 900,
                    "text": "Hello sky",
                    "element": {"singer": "v1"},
                    "syllabus": [
                        {"time": 1000, "duration": 200, "text": "Hel"},
                        {"time": 1200, "duration": 200, "text": "lo "},
                        {"time": 1500, "duration": 300, "text": "sky"},
                    ],
                    "translation": {"lang": "id", "text": "Halo langit"},
                },
                # Separate backing row immediately after a main line -> attaches to it
                {
                    "time": 1500,
                    "duration": 300,
                    "text": "(Oh)",
                    "element": {"singer": "v2"},
                    "syllabus": [{"time": 1500, "duration": 250, "text": "(Oh)", "isBackground": True}],
                },
            ],
        }
        lines = lyrics_plus.parse_lyrics_plus(data)["lines"]
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0]["text"], "")
        self.assertEqual(lines[0]["bg"]["text"], "Intro ooh")
        self.assertEqual(lines[1]["text"], "Hello sky")
        self.assertEqual(lines[1]["trans"], "Halo langit")
        self.assertEqual(lines[1]["bg"]["text"], "Oh")
        self.assertEqual(lines[1]["bg"]["words"], [{"t": 1500, "d": 250, "text": "Oh"}])

    def test_enhanced_lrc_fallback_carries_structured_translations(self):
        data = {
            "type": "Line",
            "lyrics": [
                {"time": 1015, "text": "Sky", "translation": {"lang": "id", "text": "Langit"}},
                {"time": 3590, "text": "Distant lyric", "translation": {"lang": "id", "text": "Terlalu jauh"}},
            ],
            "syncedLyrics": "[00:01.01]<00:01.01>Sky<00:01.80>\n[00:03.00]<00:03.00>Stars<00:03.20>",
        }
        lines = lyrics_plus.parse_lyrics_plus(data)["lines"]
        self.assertEqual([l.get("trans") for l in lines], ["Langit", None])
        self.assertEqual(lines[0]["words"][0]["text"], "Sky")

    def test_mirror_fallback_uses_second_mirror_on_failure(self):
        seen = []

        def fake_open(req, timeout=8):
            seen.append(req.full_url)
            if "binimum.org" in req.full_url:
                raise _http_error(req.full_url, 503, "Service Unavailable")
            return _FakeResponse(json.dumps(REAL_LYRICSPLUS_FIXTURE))

        with mock.patch("senada.net.urlopen", side_effect=fake_open):
            found = lyrics.fetch_lyrics_plus({"name": "APT. (Official Video)", "artists": "ROSÉ - Topic, Bruno Mars",
                                              "durationMs": 170000, "videoId": "ekr2nIex040"})
        self.assertIsNotNone(found)
        self.assertEqual(len(seen), 2)
        self.assertIn("binimum.org", seen[0])
        self.assertIn("prjktla.my.id", seen[1])
        self.assertIn("title=APT.", seen[0])
        self.assertIn("id=ekr2nIex040", seen[0])


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class TtmlBackingVocals(unittest.TestCase):
    def test_word_timed_xbg_nested_spans_strip_brackets_and_keep_duet_voices(self):
        ttml = """<tt xmlns="http://www.w3.org/ns/ttml"
            xmlns:ttm="http://www.w3.org/ns/ttml#metadata"
            xmlns:itunes="http://music.apple.com/lyric-ttml-internal"
            itunes:timing="Word">
          <head><metadata>
            <iTunesMetadata xmlns="http://music.apple.com/lyric-ttml-internal">
              <translations><translation type="subtitle" xml:lang="en-US"><text for="L1">Calm night</text></translation></translations>
              <transliterations><transliteration xml:lang="id-Latn"><text for="L1"><span xmlns="http://www.w3.org/ns/ttml" begin="1.0" end="1.8">Malam</span> <span xmlns="http://www.w3.org/ns/ttml" begin="2.0" end="2.8">tenang</span></text></transliteration></transliterations>
            </iTunesMetadata>
          </metadata></head>
          <body>
            <div ttm:agent="v1">
              <p begin="1.000" end="4.200" itunes:key="L1">
                <span begin="1.000" end="1.800">Malam</span> <span begin="2.000" end="2.800">tenang</span>
                <span ttm:role="x-bg" begin="2.900" end="4.200">
                  <span begin="2.900" end="3.400">(ooh</span> <span begin="3.500" end="4.200">yeah)</span>
                </span>
              </p>
              <p begin="4.500" end="7.000" ttm:agent="v2">
                <span begin="4.500" end="5.100">Aku</span> <span begin="5.100" end="5.700">datang</span>
                <span ttm:role="x-bg">(<span begin="5.800" end="6.300">oh</span> <span begin="6.400" end="6.900">stay</span>)</span>
              </p>
            </div>
          </body>
        </tt>"""
        lines = lyrics.parse_ttml(ttml)["lines"]
        self.assertEqual(len(lines), 2)

        first = lines[0]
        self.assertEqual(first["text"], "Malam tenang")
        self.assertEqual(first["roman"], "Malam tenang")
        self.assertEqual(first["trans"], "Calm night")
        self.assertEqual(first["voice"], "v1")
        self.assertEqual(first["words"], [
            {"t": 1000, "d": 800, "text": "Malam "},
            {"t": 2000, "d": 800, "text": "tenang"},
        ])
        self.assertEqual(first["bg"], {
            "t": 2900,
            "text": "ooh yeah",
            "words": [
                {"t": 2900, "d": 500, "text": "ooh "},
                {"t": 3500, "d": 700, "text": "yeah"},
            ],
            "end": 4200,
        })

        second = lines[1]
        self.assertEqual(second["text"], "Aku datang")
        self.assertEqual(second["voice"], "v2")
        self.assertEqual(second["bg"], {
            "t": 5800,
            "text": "oh stay",
            "words": [
                {"t": 5800, "d": 500, "text": "oh "},
                {"t": 6400, "d": 500, "text": "stay"},
            ],
            "end": 6900,
        })

    def test_plain_leaf_xbg_span_and_backing_only_paragraph(self):
        ttml = """<tt xmlns="http://www.w3.org/ns/ttml" xmlns:ttm="http://www.w3.org/ns/ttml#metadata">
          <body>
            <div ttm:agent="v1">
              <p begin="1.000" end="4.000">Main line <span ttm:role="x-bg" begin="2.500" end="3.800">(backing vocal)</span></p>
              <p begin="5.000" end="6.500" ttm:agent="v2"><span ttm:role="x-bg" begin="5.000" end="6.500">(only backing)</span></p>
            </div>
          </body>
        </tt>"""
        lines = lyrics.parse_ttml(ttml)["lines"]
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0]["text"], "Main line")
        self.assertNotIn("words", lines[0])
        self.assertEqual(lines[0]["bg"], {"t": 2500, "text": "backing vocal", "end": 3800})
        self.assertEqual(lines[1]["text"], "")
        self.assertEqual(lines[1]["voice"], "v2")
        self.assertEqual(lines[1]["bg"], {"t": 5000, "text": "only backing", "end": 6500})

    def test_legacy_nested_span_and_inline_bracket_split(self):
        ttml = """<tt xmlns="http://www.w3.org/ns/ttml" xmlns:itunes="http://music.apple.com/lyric-ttml-internal" itunes:timing="Word">
          <body><div>
            <p begin="1.0" end="4.0"><span begin="1.0" end="2.0">Hello</span> <span begin="2.5" end="3.8"><span begin="2.5" end="3.0">ooh</span> <span begin="3.1" end="3.8">yeah</span></span></p>
            <p begin="5.0" end="8.0">Stay here (mmm yeah)</p>
            <p begin="9.0" end="10.0">(Instrumental)</p>
          </div></body>
        </tt>"""
        lines = lyrics.parse_ttml(ttml)["lines"]
        self.assertEqual(lines[0]["text"], "Hello")
        self.assertEqual(lines[0]["bg"]["text"], "ooh yeah")
        self.assertEqual(lines[1]["text"], "Stay here")
        self.assertEqual(lines[1]["bg"], {"t": 5000, "text": "mmm yeah", "end": 8000})
        self.assertEqual(lines[2]["text"], "(Instrumental)")
        self.assertNotIn("bg", lines[2])


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class LineEndsWithBg(unittest.TestCase):
    def test_main_end_comes_from_main_words_and_bg_only_line_does_not_break(self):
        raw = [
            {
                "t": 1000,
                "text": "Hello world",
                "words": [{"t": 1000, "d": 500, "text": "Hello "}, {"t": 1500, "d": 500, "text": "world"}],
                "bg": {"t": 2200, "text": "ooh", "words": [{"t": 2200, "d": 900, "text": "ooh"}]},
            },
            {
                "t": 4000,
                "text": "",
                "bg": {"t": 4000, "text": "echo", "words": [{"t": 4000, "d": 700, "text": "echo"}]},
            },
            {"t": 6000, "text": "Next line", "words": [{"t": 6000, "d": 600, "text": "Next line"}]},
        ]
        ended = lyrics.with_line_ends(raw)
        # Main line ends at 2000 (main words), not 3100 (bg words)
        self.assertEqual(ended[0]["end"], 2000)
        self.assertEqual(ended[0]["bg"]["end"], 3100)
        # Backing-only line has no main end and gets its bg end computed without mutating input
        self.assertNotIn("end", ended[1])
        self.assertEqual(ended[1]["bg"]["end"], 4700)
        self.assertNotIn("end", raw[1]["bg"])


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class BetterLyricsMirrorFallback(unittest.TestCase):
    TTML = """<tt xmlns="http://www.w3.org/ns/ttml" xmlns:itunes="http://music.apple.com/lyric-ttml-internal" itunes:timing="Word">
      <body><div><p begin="1.0" end="2.0"><span begin="1.0" end="2.0">Hello</span></p></div></body>
    </tt>"""

    def test_primary_401_falls_back_to_boidu_mirror(self):
        seen = []

        def fake_open(req, timeout=10):
            seen.append(req.full_url)
            if "api.betterlyrics.org" in req.full_url:
                raise _http_error(req.full_url, 401, "Unauthorized", b'{"error":"API key required"}')
            return _FakeResponse(json.dumps({"ttml": self.TTML}))

        with mock.patch("senada.net.urlopen", side_effect=fake_open):
            found = lyrics.fetch_betterlyrics({"name": "Song", "artists": "Artist", "durationMs": 180000})
        self.assertIsNotNone(found)
        self.assertEqual(found["lines"][0]["text"], "Hello")
        self.assertEqual(len(seen), 2)
        self.assertIn("api.betterlyrics.org", seen[0])
        self.assertIn("lyrics-api.boidu.dev", seen[1])

    def test_both_mirrors_401_returns_none_and_auto_moves_on_to_lyricsplus(self):
        def fake_open(req, timeout=10):
            if "betterlyrics" in req.full_url or "boidu.dev" in req.full_url:
                raise _http_error(req.full_url, 401, "Unauthorized", b'{"error":"API key required"}')
            if "lyricsplus" in req.full_url:
                return _FakeResponse(json.dumps(REAL_LYRICSPLUS_FIXTURE))
            raise AssertionError(f"Unexpected URL: {req.full_url}")

        track = {"name": "APT.", "artists": "ROSÉ, Bruno Mars", "durationMs": 170000}
        with mock.patch("senada.net.urlopen", side_effect=fake_open):
            self.assertIsNone(lyrics.fetch_betterlyrics(track))
            found = lyrics.fetch_lyrics(track, "auto")
        self.assertEqual(found["source"], "lyricsplus")
        self.assertEqual(len(found["lines"]), 4)


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class OtherConsumers(unittest.TestCase):
    def test_lyric_search_finds_backing_vocal_text(self):
        data = {
            "synced": True,
            "lines": [
                {"t": 1000, "text": "I been enough", "bg": {"t": 2000, "text": "midnight echo"}},
                {"t": 4000, "text": "", "bg": {"t": 4000, "text": "distant starlight"}},
            ],
        }
        hit1 = lyric_search.match_lyrics("midnight echo", data)
        self.assertIsNotNone(hit1)
        self.assertEqual(hit1["timeMs"], 1000)
        self.assertIn("midnight echo", hit1["line"])

        hit2 = lyric_search.match_lyrics("distant starlight", data)
        self.assertIsNotNone(hit2)
        self.assertEqual(hit2["timeMs"], 4000)
        self.assertEqual(hit2["line"], "distant starlight")

    def test_remote_lyrics_state_exposes_bg_text(self):
        class FakePlayer(QObject):
            stateChanged = Signal()
            positionChanged = Signal()
            state = {}
            position = 0

        class FakeLyrics(QObject):
            changed = Signal()
            currentChanged = Signal()
            offsetChanged = Signal()
            status = "ready"
            synced = True
            current = 0
            offset = 0
            lines = [{"t": 1000, "text": "Main", "sub": "Sub", "bg": {"t": 1500, "text": "Ooh"}}]

        r = remote.Remote(FakePlayer(), {}, FakeLyrics())
        self.addCleanup(r.close)
        state = r.lyrics_state()
        self.assertEqual(state["lines"][0]["bg"], "Ooh")


BG_QML_SCRIPT = r'''
import sys
from pathlib import Path
from PySide6.QtCore import QObject, QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

QQuickStyle.setStyle("Basic")
app = QGuiApplication([])
qml_dir = Path(sys.argv[1])
engine = QQmlEngine()
comp = QQmlComponent(engine)
comp.setData(b"""import QtQuick
import QtQuick.Window

Window {
    id: win
    visible: true
    width: 480
    height: 300
    color: "#111111"
    property real pos: 0
    property bool parentActive: false
    property string motionMode: "none"
    property string highlightMode: "karaoke"
    property var bgData: ({
        t: 3000,
        end: 4000,
        text: "ooh yeah",
        words: [
            { t: 3000, d: 400, text: "ooh " },
            { t: 3500, d: 500, text: "yeah" }
        ]
    })
    Binding { target: Theme; property: "lyricsHighlight"; value: win.highlightMode }
    Binding { target: Theme; property: "lyricsMotion"; value: win.motionMode }

    LyricLine {
        id: mainLine
        objectName: "mainLine"
        width: 400
        baseSize: 24
        line: ({ t: 1000, text: "Main line", side: "end", bg: win.bgData })
    }
    LyricLine {
        id: bgOnlyMain
        objectName: "bgOnlyMain"
        width: 400
        line: ({ t: 3000, text: "", bg: win.bgData })
    }
    BackingVocalLine {
        id: bgLine
        objectName: "bgLine"
        y: 60
        width: 400
        bg: win.bgData
        parentActive: win.parentActive
        parentEnd: 4200
        synced: true
        side: mainLine.side
        baseSize: mainLine.baseSize
        position: win.pos
        playing: false
        motion: win.motionMode
    }
    function bgAlign() { return bgLine.lyricLine.horizontalAlignment }
}""", QUrl.fromLocalFile(str(qml_dir / "bg_test.qml")))
root = comp.create()
assert root is not None, "\n".join(e.toString() for e in comp.errors())

def verify():
    try:
        from PySide6.QtCore import QMetaObject, Qt, Q_RETURN_ARG
        main = root.findChild(QObject, "mainLine")
        bg_only = root.findChild(QObject, "bgOnlyMain")
        bg = root.findChild(QObject, "bgLine")
        inner = bg.findChild(QObject, "backingLyricLine")

        # Backing-only main line renders empty text rather than a musical note placeholder
        assert bg_only.property("plain") == "", bg_only.property("plain")

        # Inherits duet side alignment ("end" -> Qt.AlignRight == 2) and smaller (~0.7x) font size
        align = QMetaObject.invokeMethod(root, "bgAlign", Qt.DirectConnection, Q_RETURN_ARG("QVariant"))
        align = align.toVariant() if hasattr(align, "toVariant") else align
        assert align == 2, align
        main_px = main.property("font").pixelSize()
        bg_px = inner.property("font").pixelSize()
        assert 0.6 <= bg_px / main_px <= 0.78, (bg_px, main_px)

        # Outside +/-500ms window and parent inactive -> hidden, zero height & opacity
        root.setProperty("pos", 2499)
        QTest.qWait(30)
        assert not bg.property("shown")
        assert bg.property("height") == 0, bg.property("height")
        assert bg.property("opacity") == 0, bg.property("opacity")

        # Entering window at bg.t - 500 -> shown, positive height, dimmer (~0.72) opacity
        root.setProperty("pos", 2500)
        QTest.qWait(30)
        assert bg.property("shown")
        assert bg.property("height") > 0, bg.property("height")
        assert abs(bg.property("opacity") - 0.72) < 0.02, bg.property("opacity")

        # Karaoke word fill runs on the bg line via LyricLine
        root.setProperty("pos", 3200)   # half way through "ooh "
        QTest.qWait(30)
        mid = inner.property("sungChars")
        root.setProperty("pos", 4000)   # end of "yeah"
        QTest.qWait(30)
        end = inner.property("sungChars")
        assert 0 < mid < end and end >= len("ooh yeah") - 0.01, (mid, end)

        # Still visible at bg.end + 500, gone at bg.end + 501
        root.setProperty("pos", 4500)
        QTest.qWait(30)
        assert bg.property("shown")
        root.setProperty("pos", 4501)
        QTest.qWait(30)
        assert not bg.property("shown")
        assert bg.property("height") == 0

        # Visible even before window when parent line is active
        root.setProperty("pos", 1000)
        root.setProperty("parentActive", True)
        QTest.qWait(30)
        assert bg.property("shown")
        assert bg.property("height") > 0

        # With slide motion enabled, exit animates height/opacity smoothly to zero
        root.setProperty("motionMode", "slide")
        root.setProperty("parentActive", False)
        QTest.qWait(450)
        assert not bg.property("shown")
        assert bg.property("height") == 0, bg.property("height")
        assert bg.property("opacity") == 0, bg.property("opacity")

        print("BG_QML_OK")
        app.quit()
    except Exception:
        import traceback
        traceback.print_exc()
        app.exit(1)

QTimer.singleShot(100, verify)
sys.exit(app.exec())
'''


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class BackingVocalQml(unittest.TestCase):
    def test_backing_vocal_appears_only_in_window_with_karaoke_and_duet_side(self):
        result = subprocess.run(
            [sys.executable, "-c", BG_QML_SCRIPT, str(Path(__file__).parent.parent / "qml")],
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"},
            capture_output=True, text=True, timeout=40,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr[-3000:])
        self.assertIn("BG_QML_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
