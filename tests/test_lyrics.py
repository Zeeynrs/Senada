"""Offline tests for senada.lyrics (run: python -m unittest discover tests)."""

import unittest
from unittest import mock

try:
    from senada import lyrics
except ImportError:  # PySide6 not installed
    lyrics = None

SYNCED = {"synced": True, "lines": [{"t": 0, "text": "synced"}]}
PLAIN = {"synced": False, "lines": [{"t": 0, "text": "plain"}]}
WORDS = {"synced": True, "lines": [{"t": 0, "text": "word", "words": [{"t": 0, "d": 400, "text": "word"}]}]}


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class AutoSource(unittest.TestCase):
    def run_auto(self, **results):
        def fetcher(name):
            def fetch(track):
                value = results.get(name)
                if isinstance(value, Exception):
                    raise value
                return value
            return fetch
        fakes = {name: fetcher(name) for name in lyrics.AUTO_ORDER}
        with mock.patch.dict(lyrics.FETCHERS, fakes):
            return lyrics.fetch_lyrics({"name": "x", "artists": "y"}, "auto")

    def test_first_synced_wins(self):
        self.assertEqual(self.run_auto(lrclib=SYNCED, netease=SYNCED)["source"], "lrclib")

    def test_timed_per_word_beats_an_earlier_source_timed_per_line(self):
        # karaoke can follow the singer only with word timing (NetEase has it for many songs)
        found = self.run_auto(betterlyrics=SYNCED, lrclib=SYNCED, netease=WORDS)
        self.assertEqual(found["source"], "netease")

    def test_timed_per_line_when_no_source_has_words(self):
        found = self.run_auto(lrclib=SYNCED, kugou=None, netease=SYNCED)
        self.assertEqual(found["source"], "lrclib")

    def test_synced_beats_earlier_plain(self):
        found = self.run_auto(lrclib=PLAIN, ytmusic=None, netease=SYNCED)
        self.assertEqual((found["source"], found["synced"]), ("netease", True))

    def test_plain_when_nothing_is_synced(self):
        found = self.run_auto(lrclib=None, ytmusic=PLAIN, netease=None)
        self.assertEqual((found["source"], found["synced"]), ("ytmusic", False))

    def test_a_failing_source_is_skipped(self):
        self.assertEqual(self.run_auto(lrclib=OSError("down"), ytmusic=SYNCED)["source"], "ytmusic")

    def test_error_only_when_every_source_failed_or_was_empty(self):
        with self.assertRaises(OSError):
            self.run_auto(lrclib=OSError("down"))
        self.assertEqual(self.run_auto()["lines"], [])

    def test_single_source_reports_nothing_found(self):
        with mock.patch.dict(lyrics.FETCHERS, {"netease": lambda t: None}):
            found = lyrics.fetch_lyrics({}, "netease")
        self.assertEqual((found["lines"], found["source"]), ([], "netease"))


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class Parsing(unittest.TestCase):
    def test_parse_lrc_sorts_and_repeats_stamps(self):
        lines = lyrics.parse_lrc("[00:05.00][00:01.50]chorus\n[00:03.00]verse")
        self.assertEqual([(l["t"], l["text"]) for l in lines], [(1500, "chorus"), (3000, "verse"), (5000, "chorus")])

    def test_parse_yrc_times_each_word(self):
        text = ('{"t":0,"c":[{"tx":"作词: "},{"tx":"Someone"}]}\n'
                '[1890,2160](1890,210,0)I (2100,540,0)make (2640,360,0)mistakes\n'
                '[27120,2850](27120,360,0)Wish (27480,480,0)a (28740,30,0)"(28770,480,0)this (29250,690,0)time(29940,30,0)"\n'
                '[500,900](500,400,0)作词 : (900,400,0)Someone\n')
        lines = lyrics.parse_yrc(text)
        self.assertEqual([l["text"] for l in lines], ["I make mistakes", 'Wish a "this time"'])
        first = lines[0]
        self.assertEqual(first["t"], 1890)
        self.assertEqual([(w["t"], w["d"], w["text"]) for w in first["words"]],
                         [(1890, 210, "I "), (2100, 540, "make "), (2640, 360, "mistakes")])
        # the words join up to the line, so the fill lands on the right letters
        self.assertTrue(all("".join(w["text"] for w in l["words"]) == l["text"] for l in lines))

    def test_netease_credit_lines_are_recognised(self):
        self.assertTrue(lyrics.CREDIT_RE.match("作词 : Baskara Putra"))
        self.assertTrue(lyrics.CREDIT_RE.match("制作人 : Chris Martin"))
        self.assertFalse(lyrics.CREDIT_RE.match("Look at the stars"))
        self.assertFalse(lyrics.CREDIT_RE.match("無敵の笑顔で荒らすメディア"))


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class LineEnds(unittest.TestCase):
    """Lyrics timed per line: karaoke fills each line up to an estimated end of the singing,
    not all the way to the next line (which may follow a long instrumental break)."""

    def song(self, gaps, text="ten letter"):
        lines, t = [], 0
        for gap in gaps:
            lines.append({"t": t, "text": text})
            t += gap
        return lines + [{"t": t, "text": text}]

    def test_a_line_before_a_long_break_ends_with_the_singing(self):
        # nine lines a second apart (100 ms a letter), then one before a 20 s break
        lines = lyrics.with_line_ends(self.song([1000] * 9 + [20000]))
        self.assertLessEqual(lines[9]["end"] - lines[9]["t"], 1500)

    def test_lines_sung_back_to_back_keep_their_whole_gap(self):
        lines = lyrics.with_line_ends(self.song([1000] * 10))
        self.assertTrue(all(l["end"] == n["t"] for l, n in zip(lines, lines[1:])))

    def test_an_end_never_passes_the_next_line(self):
        lines = lyrics.with_line_ends(self.song([3000, 400, 3000, 3000, 9000, 3000]))
        self.assertTrue(all(l["t"] < l["end"] <= n["t"] for l, n in zip(lines, lines[1:])))

    def test_the_last_line_gets_an_estimate_too(self):
        lines = lyrics.with_line_ends(self.song([1000] * 6))
        self.assertTrue(0 < lines[-1]["end"] - lines[-1]["t"] <= 1500)

    def test_a_word_timed_line_ends_with_its_last_word(self):
        # the interlude dots need it as well as karaoke
        timed = {"t": 0, "text": "a b", "words": [{"t": 0, "d": 300, "text": "a "}, {"t": 300, "d": 300, "text": "b"}]}
        lines = lyrics.with_line_ends([timed, {"t": 1000, "text": ""}, {"t": 2000, "text": "x"}])
        self.assertEqual(lines[0]["end"], 600)
        self.assertNotIn("end", timed)

    def test_a_last_word_running_into_the_next_line_ends_there(self):
        timed = {"t": 0, "text": "a", "words": [{"t": 0, "d": 1500, "text": "a"}]}
        lines = lyrics.with_line_ends([timed, {"t": 1000, "text": "b"}])
        self.assertEqual(lines[0]["end"], 1000)

    def test_empty_lines_are_left_as_they_are(self):
        lines = lyrics.with_line_ends([{"t": 0, "text": "x"}, {"t": 1000, "text": ""}, {"t": 2000, "text": "x"}])
        self.assertNotIn("end", lines[1])

    def test_too_few_lines_to_judge_the_pace_fill_up_to_the_next_line(self):
        lines = lyrics.with_line_ends(self.song([1000, 30000]))
        self.assertEqual(lines[1]["end"], lines[2]["t"])
        self.assertNotIn("end", lines[2])

    def test_stamps_a_hair_apart_do_not_shrink_the_pace(self):
        lines = lyrics.with_line_ends(self.song([1, 1, 1] + [2000] * 6))
        self.assertEqual(lines[4]["end"], lines[5]["t"])

    def test_the_given_lines_are_not_changed(self):
        original = self.song([1000] * 6)
        lyrics.with_line_ends(original)
        self.assertTrue(all("end" not in l for l in original))


if __name__ == "__main__":
    unittest.main()


class _Worker:
    def run(self, fn, ok, fail):
        try:
            result = fn()
        except Exception as e:  # noqa: BLE001
            fail(e)
        else:
            ok(result)


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class SavedWithADownload(unittest.TestCase):
    """A downloaded song keeps the lyrics found when it was downloaded. On auto, saved lyrics
    timed only per line still give way to lyrics timed per word found online."""

    LINES = {"synced": True, "source": "betterlyrics", "lines": [{"t": 0, "text": "line"}]}
    TIMED = {"synced": True, "source": "netease",
             "lines": [{"t": 0, "text": "word", "words": [{"t": 0, "d": 400, "text": "word"}]}]}

    def load(self, saved, fetched, source="auto", local=None):
        import copy
        import tempfile
        from pathlib import Path

        from PySide6.QtCore import QCoreApplication, QObject, Signal

        QCoreApplication.instance() or QCoreApplication([])

        class Player(QObject):
            trackChanged = Signal()
            positionChanged = Signal()
            state = {"uri": "yt:track:a", "name": "Song", "artists": "Artist", "durationMs": 60000}
            position = 0
            resolver = type("R", (), {"cached": lambda _self, _uri: None})()

        downloads = type("D", (), {"lyrics_for": lambda _self, _uri: copy.deepcopy(saved)})()
        settings = {"lyrics_source": source, "lyrics_extra": "off", "lyrics_translate_to": "id"}
        player = Player()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(lyrics, "OFFSET_FILE", Path(tmp) / "offsets.json"), \
                mock.patch.object(lyrics, "fetch_lyrics", return_value=fetched) as fetch:
            found = lyrics.Lyrics(player, _Worker(), settings, downloads)
            if local is not None:
                Player.state = {**Player.state, "uri": "local:file:song.mp3"}
                found.localfiles = type("L", (), {"lyrics_for": lambda _self, _uri: copy.deepcopy(local)})()
            player.trackChanged.emit()
        return found, fetch

    def test_saved_lines_give_way_to_words_found_online(self):
        found, fetch = self.load(self.LINES, self.TIMED)
        fetch.assert_called_once()
        self.assertEqual(found.sourceName, "NetEase")
        self.assertTrue(found.lines[0].get("words"))

    def test_saved_lines_stay_when_nothing_better_is_found(self):
        found, _ = self.load(self.LINES, {"synced": True, "source": "lrclib", "lines": [{"t": 0, "text": "line"}]})
        self.assertEqual(found.sourceName, "BetterLyrics")
        self.assertTrue(found.offline)
        found, _ = self.load(self.LINES, {"synced": False, "lines": [], "source": ""})
        self.assertEqual(found.sourceName, "BetterLyrics")

    def test_saved_words_are_used_without_looking(self):
        found, fetch = self.load(self.TIMED, self.LINES)
        fetch.assert_not_called()
        self.assertEqual(found.sourceName, "NetEase")

    def test_an_lrc_file_next_to_a_local_song_is_kept(self):
        found, fetch = self.load(None, self.TIMED, local={**self.LINES, "source": "file"})
        fetch.assert_not_called()
        self.assertEqual(found.sourceName, "LRC")

    def test_a_chosen_source_uses_its_saved_lyrics(self):
        _, fetch = self.load(self.LINES, self.TIMED, source="betterlyrics")
        fetch.assert_not_called()
