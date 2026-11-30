"""Favorite parts: marking the part of a song you love, keeping it with the library, and playing
only those parts (run: python -m unittest discover tests)."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PySide6.QtCore import QCoreApplication

from senada import backup, parts
from senada.crossfade import CrossfadeEngine
from senada.player import Player
from senada.plays import PlayTracker
from senada.store import LocalStore
from tests.test_crossfade import FakeMpv
from tests.test_playback_extras import engine as audio_engine
from tests.test_recovery import FakeEngine, FakeResolver, FakeStreams, SyncWorker

APP = QCoreApplication.instance() or QCoreApplication([])


def part(start_s, end_s):
    return {"startMs": start_s * 1000, "endMs": end_s * 1000}


def song(n):
    return {"uri": f"yt:track:v{n}", "id": f"v{n}", "name": f"Song {n}", "artists": "Artist", "durationMs": 200_000}


# ---- the parts of one song -----------------------------------------------------------------

class Parts(unittest.TestCase):
    def test_a_part_is_added_in_order(self):
        found, status = parts.add([part(100, 130)], 20_000, 45_000)
        self.assertEqual(status, "added")
        self.assertEqual(found, [part(20, 45), part(100, 130)])

    def test_start_and_end_the_wrong_way_round_still_make_the_part(self):
        self.assertEqual(parts.add([], 45_000, 20_000), ([part(20, 45)], "added"))

    def test_an_overlapping_part_is_joined_with_the_one_it_touches(self):
        found, status = parts.add([part(20, 45), part(100, 130)], 40_000, 60_000)
        self.assertEqual(status, "merged")
        self.assertEqual(found, [part(20, 60), part(100, 130)])
        # one that bridges two parts makes them one
        self.assertEqual(parts.add(found, 55_000, 105_000)[0], [part(20, 130)])
        # less than MERGE_GAP_MS apart counts as touching
        self.assertEqual(parts.add([part(20, 45)], 45_500, 60_000)[0], [part(20, 60)])

    def test_too_short_or_one_too_many_is_refused_and_nothing_changes(self):
        have = [part(10, 20), part(50, 60), part(100, 110)]
        self.assertEqual(parts.add(have, 30_000, 34_000), (have, "short"))
        self.assertEqual(parts.add(have, 150_000, 170_000), (have, "full"))
        # joining an existing part is still fine with three
        self.assertEqual(parts.add(have, 55_000, 70_000), ([part(10, 20), part(50, 70), part(100, 110)], "merged"))

    def test_a_part_stops_at_the_end_of_the_song(self):
        self.assertEqual(parts.add([], 190_000, 230_000, duration_ms=200_000), ([part(190, 200)], "added"))
        self.assertEqual(parts.add([], 197_000, 230_000, duration_ms=200_000)[1], "short")

    def test_clean_repairs_what_was_stored(self):
        messy = [part(100, 130), {"startMs": "x"}, "junk", part(10, 12), part(120, 140), {"startMs": 50, "endMs": 40},
                 part(20, 30), part(40, 50), part(60, 70)]
        self.assertEqual(parts.clean(messy), [part(20, 30), part(40, 50), part(60, 70)])
        self.assertEqual(parts.clean_all({"a": [part(1, 9)], "b": [part(1, 2)], 3: [part(1, 9)], "c": "x"}),
                         {"a": [part(1, 9)]})

    def test_remove_and_find(self):
        have = [part(10, 20), part(50, 60)]
        self.assertEqual(parts.remove(have, 0), [part(50, 60)])
        self.assertEqual(parts.remove(have, 5), have)
        self.assertEqual([parts.index_at(have, ms) for ms in (5_000, 10_000, 19_999, 20_000, 55_000)], [-1, 0, 0, -1, 1])


class FromLyrics(unittest.TestCase):
    LINES = [{"t": 10_000, "text": "one"}, {"t": 14_000, "text": "two"}, {"t": 20_000, "text": "three"},
             {"t": 26_000, "text": "four", "end": 29_000}]

    def test_from_just_before_the_first_line_to_where_the_next_one_starts(self):
        self.assertEqual(parts.from_lyrics(self.LINES, 1, 2), (14_000 - parts.LEAD_IN_MS, 26_000))
        self.assertEqual(parts.from_lyrics(self.LINES, 2, 1), (14_000 - parts.LEAD_IN_MS, 26_000))  # either way round

    def test_the_lyrics_timing_correction_moves_the_part(self):
        # lyrics shown 1 s later (offset -1000): the singing is 1 s later in the song
        self.assertEqual(parts.from_lyrics(self.LINES, 1, 2, offset_ms=-1000), (15_000 - parts.LEAD_IN_MS, 27_000))

    def test_the_last_line_ends_a_little_after_it_is_sung(self):
        self.assertEqual(parts.from_lyrics(self.LINES, 2, 3), (20_000 - parts.LEAD_IN_MS, 29_000 + parts.TAIL_MS))
        bare = [dict(l) for l in self.LINES]
        bare[-1].pop("end")
        self.assertEqual(parts.from_lyrics(bare, 3, 3)[1], 26_000 + parts.LAST_LINE_MS)
        self.assertEqual(parts.from_lyrics(bare, 3, 3, duration_ms=30_000)[1], 30_000)

    def test_one_short_line_still_makes_a_part(self):
        start, end = parts.from_lyrics(self.LINES, 0, 0)
        self.assertEqual(end - start, parts.MIN_PART_MS)

    def test_no_timed_lines_no_part(self):
        self.assertIsNone(parts.from_lyrics([{"text": "plain"}], 0, 0))
        self.assertIsNone(parts.from_lyrics(self.LINES, 2, 9))
        self.assertIsNone(parts.from_lyrics([], 0, 0))


# ---- kept with the library, and in backups ------------------------------------------------

class Kept(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.path = self.dir / "library.json"

    def test_parts_are_saved_and_read_back(self):
        store = LocalStore(self.path)
        self.assertTrue(store.set_parts("yt:track:a", [part(60, 90)]))
        self.assertFalse(store.set_parts("yt:track:a", [part(60, 90)]))  # nothing changed
        store.set_parts("local:file:abc", [part(5, 15)])
        again = LocalStore(self.path)
        self.assertEqual(again.parts("yt:track:a"), [part(60, 90)])
        self.assertEqual(again.parts("local:file:abc"), [part(5, 15)])
        self.assertEqual(again.count_with_parts(["yt:track:a", "yt:track:b", "yt:track:a", "local:file:abc"]), 2)
        again.set_parts("yt:track:a", [])
        self.assertEqual(LocalStore(self.path).parts("yt:track:a"), [])
        self.assertNotIn("yt:track:a", json.loads(self.path.read_text())["parts"])

    def test_a_damaged_file_is_cleaned_up(self):
        self.path.write_text(json.dumps({"liked": [], "parts": {"x": [part(1, 2)], "y": [part(10, 40)], "z": 5}}))
        store = LocalStore(self.path)
        self.assertEqual(store.snapshot()["parts"], {"y": [part(10, 40)]})
        self.path.write_text(json.dumps({"parts": ["not", "a", "dict"]}))
        self.assertEqual(LocalStore(self.path).snapshot()["parts"], {})

    def test_backup_round_trip(self):
        store = LocalStore(self.path)
        store.set_liked(song(1), True)
        store.set_parts("yt:track:v1", [part(60, 90), part(120, 140)])
        file = self.dir / "b.json"
        file.write_text(json.dumps(backup.make_backup(store.snapshot(), None)))
        got = backup.read_backup(file)
        self.assertEqual(got["library"]["parts"], {"yt:track:v1": [part(60, 90), part(120, 140)]})
        self.assertEqual(backup.summary(got)["parts"], 1)
        fresh = LocalStore(self.dir / "other.json")
        fresh.replace(got["library"])
        self.assertEqual(fresh.parts("yt:track:v1"), [part(60, 90), part(120, 140)])

    def test_an_older_backup_without_parts_still_reads(self):
        file = self.dir / "old.json"
        file.write_text(json.dumps(backup.make_backup({"liked": [song(1)]}, None)))
        got = backup.read_backup(file)
        self.assertNotIn("parts", got["library"])
        self.assertEqual(backup.summary(got)["parts"], 0)

    def test_damaged_parts_in_a_backup_are_refused(self):
        file = self.dir / "bad.json"
        data = backup.make_backup({"liked": [song(1)]}, None)
        data["library"]["parts"] = ["nope"]
        file.write_text(json.dumps(data))
        with self.assertRaises(backup.BackupError):
            backup.read_backup(file)

    def test_merging_keeps_the_parts_you_have(self):
        current = {"liked": [], "playlists": [], "saved": [], "history": [], "parts": {"a": [part(10, 20)]}}
        incoming = {"liked": [], "playlists": [], "saved": [], "history": [],
                    "parts": {"a": [part(50, 60)], "b": [part(30, 40)]}}
        out = backup.merge_library(current, incoming)
        self.assertEqual(out["parts"], {"a": [part(10, 20)], "b": [part(30, 40)]})
        self.assertEqual(current["parts"], {"a": [part(10, 20)]})  # the input is left alone

    def test_restore_brings_the_parts_back(self):
        store = LocalStore(self.path)
        store.set_parts("yt:track:mine", [part(10, 20)])
        file = self.dir / "b.json"
        file.write_text(json.dumps(backup.make_backup({"parts": {"yt:track:theirs": [part(30, 40)]}}, None)))
        settings = mock.Mock()
        settings.snapshot.return_value = {}
        b = backup.Backup(store, settings)
        from PySide6.QtCore import QUrl
        with mock.patch.object(backup, "AUTO_DIR", self.dir / "backups"):
            self.assertTrue(b.restore(QUrl.fromLocalFile(str(file)), "merge", False))
            self.assertEqual(store.parts("yt:track:mine"), [part(10, 20)])
            self.assertEqual(store.parts("yt:track:theirs"), [part(30, 40)])
            self.assertTrue(b.restore(QUrl.fromLocalFile(str(file)), "replace", False))
            self.assertEqual(store.parts("yt:track:mine"), [])
            self.assertEqual(store.parts("yt:track:theirs"), [part(30, 40)])


# ---- playing only the parts ----------------------------------------------------------------

class PartEngine(FakeEngine):
    """The fake engine, with the start position of a song and the crossfade's part."""

    def __init__(self):
        super().__init__()
        self.queued, self.cut = [], []

    def play(self, url, start_ms=0):
        self.played.append((url, start_ms))

    def queue_next(self, url, start_ms=0):
        self.queued.append((url, start_ms))

    def set_part(self, start_ms, end_ms):
        self.cut.append((start_ms, end_ms))

    def pos(self, *seconds):
        for s in seconds:
            self.positionChanged.emit(int(s * 1000))


class CachedStreams(FakeStreams):
    def cached(self, vid):
        return self.urls.get(vid)


class Medley(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.store = LocalStore(self.dir / "library.json")
        self.store.set_parts("yt:track:v1", [part(60, 90)])
        self.store.set_parts("yt:track:v3", [part(10, 20), part(100, 130)])
        self.engine, self.worker = PartEngine(), SyncWorker()
        self.toasts = []
        self.worker.error.connect(self.toasts.append)
        matches = {f"yt:track:v{n}": {"v": f"v{n}", "s": 100} for n in range(1, 6)}
        self.player = Player(self.worker, self.engine, FakeResolver(matches), {}, self.store, None)
        self.player.streams = CachedStreams({f"v{n}": f"https://audio/{n}" for n in range(1, 6)})
        self.tracks = [song(1), song(2), song(3)]

    def test_only_the_songs_with_parts_play_from_the_start_of_their_part(self):
        self.player.playFavoriteParts(self.tracks)
        self.assertEqual([t["uri"] for t in self.player.fullQueue()], ["yt:track:v1", "yt:track:v3"])
        self.assertEqual(self.player.partMode, "medley")
        self.assertEqual(self.engine.played, [("https://audio/1", 60_000)])
        self.assertEqual(self.player.position, 60_000)
        self.assertEqual(self.engine.cut[-1], (60_000, 90_000))  # its only part is its last: the crossfade ends there
        # the next song is lined up from its first part
        self.engine.pos(60)
        self.assertEqual(self.engine.queued[-1], ("https://audio/3", 10_000))

    def test_each_part_in_turn_then_the_next_song_and_the_end(self):
        self.player.playFavoriteParts(self.tracks)
        self.engine.pos(60, 75, 89.9)  # the part is over
        self.assertEqual(self.player.state["uri"], "yt:track:v3")
        self.assertEqual(self.engine.played[-1], ("https://audio/3", 10_000))
        self.assertEqual(self.engine.cut[-1], (0, 0))  # another part follows in the same song
        self.engine.pos(10, 15, 19.9)
        self.assertEqual(self.engine.seeks, [100_000])  # on to the song's second part
        self.assertEqual(self.player.partIndex, 1)
        self.assertEqual(self.engine.cut[-1], (100_000, 130_000))
        self.engine.pos(100, 129.9)
        self.assertEqual(self.engine.stopped, 1)  # the medley is over
        self.assertFalse(self.player.state["isPlaying"])
        self.assertEqual(self.player.partMode, "")

    def test_positions_of_the_song_before_do_not_end_the_new_part(self):
        self.store.set_parts("yt:track:v2", [part(80, 100)])
        self.player.playFavoriteParts(self.tracks)
        self.engine.pos(60, 89.9)
        self.assertEqual(self.player.state["uri"], "yt:track:v2")
        self.engine.pos(99.5)  # still the old song, far from where the new part starts
        self.assertEqual(self.player.state["uri"], "yt:track:v2")
        self.engine.pos(80, 99.9)
        self.assertEqual(self.player.state["uri"], "yt:track:v3")

    def test_a_seek_inside_a_part_stays_in_the_mode_and_outside_leaves_it(self):
        self.player.playFavoriteParts([song(3)])
        self.engine.pos(10)
        self.player.seek(110_000)  # into the second part
        self.assertEqual((self.player.partMode, self.player.partIndex), ("medley", 1))
        self.player.seek(50_000)  # between them: whole songs again
        self.assertEqual((self.player.partMode, self.player.partIndex), ("", -1))
        self.assertIn("Favorite parts off: playing whole songs", self.toasts)
        self.engine.pos(50, 129.9, 131)
        self.assertEqual(self.engine.seeks, [110_000, 50_000])  # nothing more: the song just plays on

    def test_another_song_picked_means_whole_songs_again(self):
        self.player.playFavoriteParts(self.tracks)
        self.player.playUris(["yt:track:v3"], 0)
        self.assertEqual(self.player.partMode, "")
        self.assertEqual(self.engine.played[-1], ("https://audio/3", 0))

    def test_a_song_from_a_lyrics_search_plays_whole_again(self):
        self.player.playFavoriteParts(self.tracks)
        self.player.play_from(song(3), 45_000)
        self.assertEqual(self.player.partMode, "")
        self.assertEqual(self.engine.played[-1][0], "https://audio/3")
        self.assertEqual(self.player.position, 45_000)  # from the line found, not from its part

    def test_turning_it_off_lets_the_song_play_on(self):
        self.player.playFavoriteParts(self.tracks)
        self.engine.pos(60, 70)
        self.player.stopFavoriteParts()
        self.assertEqual(self.player.partMode, "")
        self.assertEqual(self.engine.cut[-1], (0, 0))
        self.assertEqual(self.engine.queued[-1], ("https://audio/3", 0))  # the next song from its beginning
        self.engine.pos(89.9, 95)
        self.assertEqual(self.player.state["uri"], "yt:track:v1")

    def test_the_medley_does_not_go_on_with_similar_music(self):
        self.player.setAutoplay(True)
        self.player.playFavoriteParts([song(1)])
        with mock.patch("senada.player.ytmusic.up_next") as radio:
            self.engine.pos(60, 89.9)
        radio.assert_not_called()
        self.assertEqual(self.player.partMode, "")

    def test_no_parts_no_medley(self):
        self.player.playFavoriteParts([song(2), song(4)])
        self.assertEqual(self.engine.played, [])
        self.assertIn("No favorite parts here yet", self.toasts)

    def test_queue_medley_starts_from_the_song_playing(self):
        self.player._start_queue([song(3), song(1), song(2)], 1)
        self.player.playQueueParts()
        self.assertEqual([t["uri"] for t in self.player.fullQueue()], ["yt:track:v1"])


class OnePart(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.store = LocalStore(self.dir / "library.json")
        self.engine, self.worker = PartEngine(), SyncWorker()
        self.toasts = []
        self.worker.error.connect(self.toasts.append)
        matches = {f"yt:track:v{n}": {"v": f"v{n}", "s": 100} for n in range(1, 4)}
        self.player = Player(self.worker, self.engine, FakeResolver(matches), {}, self.store, None)
        self.player.streams = CachedStreams({f"v{n}": f"https://audio/{n}" for n in range(1, 4)})
        self.player._start_queue([song(1), song(2)], 0)
        self.engine.pos(30)

    def test_marking_by_hand(self):
        self.player.markPartStart()
        self.assertEqual(self.player.partMark, 30_000)
        self.engine.pos(52)
        self.player.markPartEnd()
        self.assertEqual(self.player.favoriteParts, [part(30, 52)])
        self.assertEqual(self.player.partMark, -1)
        self.assertTrue(self.player.hasParts("yt:track:v1"))
        self.assertEqual(self.player.countWithParts(["yt:track:v1", "yt:track:v2"]), 1)
        self.assertIn("Saved as a favorite part", self.toasts)

    def test_a_restored_backup_shows_its_parts(self):
        before = self.player.partsRevision
        self.store.replace({"parts": {"yt:track:v1": [part(60, 90)]}})
        self.player.reload_parts()
        self.assertEqual(self.player.favoriteParts, [part(60, 90)])
        self.assertGreater(self.player.partsRevision, before)

    def test_from_the_lyrics(self):
        lines = [{"t": 40_000, "text": "a"}, {"t": 50_000, "text": "b"}, {"t": 60_000, "text": "c"}]
        self.player.addPartFromLyrics(lines, 0, 1, 0)
        self.assertEqual(self.player.favoriteParts, [part(40 - parts.LEAD_IN_MS / 1000, 60)])

    def test_too_short_and_too_many_say_why(self):
        self.player.addPart(10_000, 12_000)
        self.assertIn("A favorite part is at least 5 seconds long", self.toasts)
        for s in (10, 40, 70):
            self.player.addPart(s * 1000, s * 1000 + 10_000)
        self.player.addPart(100_000, 120_000)
        self.assertIn("A song keeps up to 3 favorite parts: remove one first", self.toasts)
        self.player.removePart(0)
        self.assertEqual(self.player.favoriteParts, [part(40, 50), part(70, 80)])
        self.assertEqual(self.store.parts("yt:track:v1"), [part(40, 50), part(70, 80)])

    def test_a_part_plays_and_then_the_song_goes_on(self):
        self.player.addPart(60_000, 90_000)
        self.player.playPart(0)
        self.assertEqual(self.engine.seeks, [60_000])
        self.assertEqual((self.player.partMode, self.player.partIndex), ("part", 0))
        self.assertEqual(self.engine.cut[-1], (0, 0))  # not the medley: the crossfade waits for the song's end
        self.engine.pos(60, 89.9)
        self.assertEqual(self.player.partMode, "")
        self.engine.pos(95)
        self.assertEqual(self.player.state["uri"], "yt:track:v1")  # still the same song
        self.assertEqual(self.engine.seeks, [60_000])

    def test_loop_the_part(self):
        self.player.addPart(60_000, 90_000)
        self.player.seek(65_000)
        self.player.setPartLoop(True)  # the part the position is in
        self.assertEqual((self.player.partMode, self.player.partIndex, self.player.partLoop), ("part", 0, True))
        self.engine.pos(65, 89.9)
        self.assertEqual(self.engine.seeks, [65_000, 60_000])
        self.engine.pos(60, 89.9)
        self.assertEqual(self.engine.seeks, [65_000, 60_000, 60_000])
        self.player.next()  # another song: the loop is over
        self.assertFalse(self.player.partLoop)

    def test_previous_starts_the_part_again(self):
        self.player.addPart(60_000, 90_000)
        self.player.playPart(0)
        self.engine.pos(60, 70)
        self.player.previous()
        self.assertEqual(self.engine.seeks, [60_000, 60_000])
        self.assertEqual(self.player.partMode, "part")

    def test_listening_counts_from_the_part_and_a_jump_is_not_listening(self):
        self.store.set_parts("yt:track:v2", [part(60, 90)])
        self.store.set_parts("yt:track:v1", [part(20, 40)])
        tracker = PlayTracker(self.player)
        heard = []
        tracker.finished.connect(lambda t, ms, at: heard.append((t["uri"], ms)))
        self.player.playFavoriteParts([song(2), song(1)])
        self.player._on_engine_state(True)
        self.engine.pos(60, 61, 62, 63)
        self.player.seek(70_000)  # a seek inside the part is still not listening
        self.engine.pos(70, 71)
        self.player.next()
        self.assertEqual(heard, [("yt:track:v2", 4_000)])


class Crossfade(unittest.TestCase):
    def setUp(self):
        self.made = []
        self.xf = CrossfadeEngine(lambda tag: self.made.append(FakeMpv(tag)) or self.made[-1])
        self.a = self.made[0]
        self.ended = []
        self.xf.trackEnded.connect(lambda: self.ended.append(True))
        self.xf.set_crossfade(6)
        self.b = self.made[1]

    def test_the_fade_starts_before_the_part_ends_and_the_next_song_at_its_part(self):
        self.xf.set_part(60_000, 90_000)
        self.xf.queue_next("song2", 30_000)
        self.a.positionChanged.emit(80_000)
        self.assertEqual(self.b.did("play"), [])
        self.a.positionChanged.emit(84_500)
        self.assertEqual(self.b.did("play"), [("play", "song2", 30_000)])
        self.assertEqual(self.ended, [True])
        self.xf.play("song2", 30_000)  # the player's own play: already playing from there
        self.assertEqual(len(self.b.did("play")), 1)

    def test_a_short_part_fades_over_half_its_length(self):
        self.xf.set_part(60_000, 66_000)
        self.xf.queue_next("song2")
        self.a.positionChanged.emit(62_500)
        self.assertEqual(self.ended, [])
        self.a.positionChanged.emit(63_500)
        self.assertEqual(self.b.did("play"), [("play", "song2")])

    def test_before_the_part_nothing_fades(self):
        self.xf.set_part(60_000, 70_000)
        self.xf.queue_next("song2")
        self.a.positionChanged.emit(5_000)
        self.assertEqual(self.ended, [])


class Mpv(unittest.TestCase):
    def test_a_song_starts_at_its_part_with_a_file_option(self):
        e, sent = audio_engine()
        e.play("https://audio/1", 61_500)
        self.assertIn({"name": "loadfile", "url": "https://audio/1", "flags": "replace",
                       "options": {"start": "61.500"}}, sent)
        e.play("https://audio/2")
        self.assertIn(["loadfile", "https://audio/2", "replace"], sent)

    def test_the_next_song_is_lined_up_again_when_its_start_changes(self):
        e, sent = audio_engine()
        e.queue_next("https://audio/2", 10_000)
        e.queue_next("https://audio/2", 10_000)
        e.queue_next("https://audio/2")
        loads = [c for c in sent if (c[0] if isinstance(c, list) else c["name"]) == "loadfile"]
        self.assertEqual(loads, [{"name": "loadfile", "url": "https://audio/2", "flags": "append",
                                  "options": {"start": "10.000"}},
                                 ["loadfile", "https://audio/2", "append"]])


if __name__ == "__main__":
    unittest.main()
