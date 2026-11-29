"""Offline tests for senada.lyrics (run: python -m unittest discover tests)."""

import unittest
from unittest import mock

try:
    from senada import lyrics
except ImportError:  # PySide6 not installed
    lyrics = None

SYNCED = {"synced": True, "lines": [{"t": 0, "text": "synced"}]}
PLAIN = {"synced": False, "lines": [{"t": 0, "text": "plain"}]}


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

    def test_word_timed_and_empty_lines_are_left_as_they_are(self):
        timed = {"t": 0, "text": "a b", "words": [{"t": 0, "d": 300, "text": "a "}, {"t": 300, "d": 300, "text": "b"}]}
        lines = lyrics.with_line_ends([timed, {"t": 1000, "text": ""}, {"t": 2000, "text": "x"}])
        self.assertNotIn("end", lines[0])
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
