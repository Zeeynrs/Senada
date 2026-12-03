"""QQ Music decoding and search with local lyrics and recorded response shapes."""

import base64
import json
import unittest
import zlib
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

try:
    from senada import lyrics
except ImportError:
    lyrics = None


TRACK = {"name": "Morning Light", "artists": "Demo Artist", "durationMs": 200_000}
MATCH = {"id": 9992, "mid": "000match", "name": "Morning Light", "interval": 200,
         "singer": [{"name": "Demo Artist"}]}
WRONG = {**MATCH, "id": 9991, "mid": "000wrong", "name": "Morning Light (Live)", "interval": 270}


def musicu_reply(data):
    return {"code": 0, "req": {"code": 0, "data": data}}


def desktop_songs(*songs):
    return musicu_reply({"body": {"song": {"list": list(songs)}}})


def encoded(text):
    return base64.b64encode(text.encode()).decode()


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class QqMusicTests(unittest.TestCase):
    def test_decrypts_mobile_qrc_ciphertext(self):
        from senada.lyrics_qq import _decrypt_qrc

        # Synthetic encrypted LRC from Senada Mobile's ZlibAndQrcCryptoTest.
        payload = ("C9686507758351C0711CF0B4CD95DCC80B0D9546C021949A5A66DB242251A3B7BBDD79144B578C8CD7EC6E0439A7F7EB"
                   "D06FA59EAB30225EA1010A6680B60B32")
        lines = lyrics.parse_lrc(_decrypt_qrc(payload))
        self.assertEqual([line["text"] for line in lines], ["Hello world", "Second line"])
        self.assertIsNone(_decrypt_qrc("DEADBEEF00112233"))

    def test_qrc_word_timing_offset_spacing_and_tail(self):
        from senada.lyrics_qq import parse_qrc

        content = "[offset:+100]\n[1100,2000]  Hello(1100,500) (1600,40)world(1640,600,0)!"
        self.assertEqual(parse_qrc(content), [{
            "t": 1000, "text": "Hello world!",
            "words": [{"t": 1000, "d": 500, "text": "Hello "}, {"t": 1540, "d": 600, "text": "world!"}],
        }])

    def test_qrc_round_trip(self):
        from senada.lyrics_qq import _decrypt_qrc, _qrc_cipher, QRC_SCHEDULES

        plain = "[1000,900]星(1000,500)光(1500,400)"
        compressed = zlib.compress(plain.encode())
        padded = compressed + b"\0" * (-len(compressed) % 8)
        # Reversing the EDE stages and their round order produces encryption.
        encrypt = tuple(schedule[::-1] for schedule in reversed(QRC_SCHEDULES))
        ciphertext = _qrc_cipher(padded, encrypt)
        self.assertNotEqual(ciphertext, padded)
        self.assertEqual(_decrypt_qrc(ciphertext.hex()), plain)

    def test_credits_duet_and_extras(self):
        from senada.lyrics_qq import _parse_payload

        result = _parse_payload({
            "lyric": ('<QrcInfos><LyricInfo><Lyric_1 LyricContent="[0,500]作词：Author "Nick"(0,500)\n'
                      '[2009,1000]男(2009,25)： He(2034,340)llo&amp;hi(2374,635)\n'
                      '[4000,500]女：Song(4000,500)\n[5000,500]混音：A Mixer(5000,500)"/></LyricInfo></QrcInfos>'),
            "trans": encoded("[00:02.00]Greeting\n[00:04.00]//\n[00:09.00]Unmatched"),
            "roma": encoded("[2009,1000]Halo(2009,1000)"),
        })
        self.assertEqual(result, {"synced": True, "lines": [
            {"t": 2009, "text": "Hello&hi", "voice": "v1", "trans": "Greeting", "roman": "Halo",
             "words": [{"t": 2034, "d": 340, "text": "He"}, {"t": 2374, "d": 635, "text": "llo&hi"}]},
            {"t": 4000, "text": "Song", "voice": "v2", "words": [{"t": 4000, "d": 500, "text": "Song"}]},
        ]})

    def test_fetch_ranks_then_requests_lrc_fallback(self):
        from senada.lyrics_qq import fetch_qqmusic

        def reply(url, headers, data):
            req = json.loads(data)["req"]
            if req["method"] == "DoSearchForQQMusicDesktop":
                self.assertEqual(req["param"]["query"], "demo artist morning light")
                return desktop_songs(WRONG, MATCH)
            self.assertEqual(req["method"], "GetPlayLyricInfo")
            self.assertEqual(req["param"]["songID"], 9992)
            if req["param"].get("qrc"):
                self.assertEqual(req["param"]["roma"], 1)
                return musicu_reply({"lyric": "", "trans": encoded("[00:04.50]Together")})
            return musicu_reply({"lyric": encoded("[00:00.00]作词：Author\n[00:04.50]合唱：一起")})

        with patch.object(lyrics, "_get_json", side_effect=reply) as request:
            result = fetch_qqmusic(TRACK)
        self.assertEqual(request.call_count, 3)
        self.assertEqual(result, {"synced": True, "lines": [
            {"t": 4500, "text": "一起", "voice": lyrics.GROUP_VOICE, "trans": "Together"},
        ]})

    def test_lrc_extras_match_at_the_centisecond_boundary(self):
        from senada.lyrics_qq import _parse_payload

        result = _parse_payload({
            "lyric": "[8039,500]星(8039,500)\n[8119,500]空(8119,500)",
            "trans": "[00:08.03]Star\n[00:08:11]Sky",
        })
        self.assertEqual([line["trans"] for line in result["lines"]], ["Star", "Sky"])

    def test_failed_lrc_request_keeps_plain_lyrics(self):
        from senada.lyrics_qq import fetch_qqmusic

        with patch.object(lyrics, "_get_json", side_effect=[
            desktop_songs(MATCH), musicu_reply({"lyric": encoded("A plain lyric line")}), OSError("timeout"),
        ]):
            self.assertEqual(fetch_qqmusic(TRACK), {"synced": False, "lines": [{"t": 0, "text": "A plain lyric line"}]})

    def test_later_candidate_error_keeps_timed_lyrics(self):
        from senada.lyrics_qq import fetch_qqmusic

        alternate = {**MATCH, "id": 9993, "mid": "000alternate", "interval": 205}
        with patch.object(lyrics, "_get_json", side_effect=[
            desktop_songs(alternate, MATCH), musicu_reply({"lyric": encoded("[00:05.00]First line")}), OSError("timeout"),
        ]):
            self.assertEqual(fetch_qqmusic(TRACK), {"synced": True, "lines": [{"t": 5000, "text": "First line"}]})

    def test_withheld_search_uses_suggestions_and_details(self):
        from senada.lyrics_qq import fetch_qqmusic

        def reply(url, headers, data=None):
            if data is None:
                self.assertEqual(urlparse(url).hostname, "c.y.qq.com")
                self.assertEqual(parse_qs(urlparse(url).query)["key"], ["demo artist morning light"])
                suggestions = [{**song, "id": str(song["id"]), "singer": "Demo Artist"} for song in (MATCH, WRONG)]
                return {"code": 0, "data": {"song": {"itemlist": suggestions}}}
            req = json.loads(data)["req"]
            if req["method"] == "DoSearchForQQMusicDesktop":
                return {"code": 0, "req": {"code": 2001}}
            if req["method"] == "get_song_detail_yqq":
                song = MATCH if req["param"]["song_mid"] == "000match" else WRONG
                return musicu_reply({"track_info": song})
            self.assertEqual(req["param"]["songID"], 9992)
            return musicu_reply({"lyric": "[1000,1500]Line(1000,1500)"})

        with patch.object(lyrics, "_get_json", side_effect=reply):
            result = fetch_qqmusic(TRACK)
        self.assertEqual(result["lines"][0]["words"], [{"t": 1000, "d": 1500, "text": "Line"}])

    def test_no_match_does_not_fetch_lyrics(self):
        from senada.lyrics_qq import fetch_qqmusic

        def reply(url, headers, data=None):
            if data is None:
                return {"code": 0, "data": {"song": {"itemlist": []}}}
            req = json.loads(data)["req"]
            self.assertEqual(req["method"], "DoSearchForQQMusicDesktop")
            return desktop_songs(WRONG)

        with patch.object(lyrics, "_get_json", side_effect=reply):
            self.assertIsNone(fetch_qqmusic(TRACK))

    def test_plain_lyrics_and_instrumental(self):
        from senada.lyrics_qq import _parse_payload

        for plain in ("[by:QQ]\n作词：Author\n男：첫 번째\n다음 줄", "作词：Author\n男：첫 번째\n다음 줄"):
            with self.subTest(plain=plain):
                result = _parse_payload({"lyric": encoded(plain)})
                self.assertEqual(result, {"synced": False, "lines": [
                    {"t": 0, "text": "첫 번째", "voice": "v1"}, {"t": 0, "text": "다음 줄"},
                ]})
        result = _parse_payload({"lyric": "[00:00.00]此歌曲为没有填词的纯音乐，请您欣赏"})
        self.assertEqual(result, lyrics._instrumental())

    def test_qqmusic_is_available_in_both_pickers_and_auto(self):
        from senada.lyrics_qq import fetch_qqmusic

        self.assertIs(lyrics.FETCHERS.get("qqmusic"), fetch_qqmusic)
        self.assertEqual(lyrics.SOURCE_NAMES.get("qqmusic"), "QQ Music")
        self.assertIn({"key": "qqmusic", "name": "QQ Music"}, lyrics.Lyrics.sources.fget(None))
        self.assertIn("qqmusic", lyrics.AUTO_ORDER)
        self.assertIn("qqmusic", lyrics.WORD_SOURCES)
