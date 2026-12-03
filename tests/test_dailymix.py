"""Daily Mixes on Home (senada/dailymix.py): which artists anchor the mixes, how the songs are
picked, the mixes kept for the day, and what a failed radio leaves behind
(run: python -m unittest discover tests)."""

import datetime
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path

try:
    from senada import dailymix, i18n, ytmusic
    from senada.catalog import Catalog
    from senada.stats import PlayLog
except ImportError:  # PySide6 not installed
    dailymix = None

TODAY = datetime.date(2026, 12, 3)
TOMORROW = TODAY + datetime.timedelta(days=1)


def track(vid, artist, *guests, uri=None):
    return {"uri": uri or f"yt:track:{vid}", "id": vid, "name": f"Song {vid}",
            "artists": ", ".join((artist,) + guests), "image": f"https://img/{vid}", "durationMs": 180_000}


def library(artists, songs=5, plays=None):
    """`songs` heard songs for each of `artists` anchors; earlier anchors are played more."""
    history, counts = [], []
    for a in range(artists):
        for s in range(songs):
            t = track(f"a{a}-{s}", f"Anchor {a}")
            history.append(t)
            counts.append((t, plays if plays is not None else max(1, artists - a)))
    return dailymix.Listening(history, [], counts)


def radio_tracks(seed, n=40):
    return [track(f"{seed}-r{i}", f"Related {seed[:3]} {i % 6}") for i in range(n)]


class FakeRadio:
    def __init__(self, result=None):
        self.result = result or radio_tracks
        self.calls = []

    def __call__(self, vid):
        self.calls.append(vid)
        return self.result(vid)


def offline(_vid):
    raise ytmusic.YTMusicError("Could not reach YouTube Music") from urllib.error.URLError("down")


def too_often(_vid):
    raise ytmusic.YTMusicError("HTTP 429") from urllib.error.HTTPError("u", 429, "Too Many Requests", {}, io.BytesIO())


@unittest.skipIf(dailymix is None, "PySide6 is not installed")
class Building(unittest.TestCase):
    def test_too_little_history_gives_no_mix_and_asks_no_radio(self):
        radio = FakeRadio()
        self.assertEqual(dailymix.build_mixes(TODAY, library(1, songs=5), radio), [])
        liked_only = dailymix.Listening([], library(4).history, [])
        self.assertEqual(dailymix.build_mixes(TODAY, liked_only, radio), [])
        # eight different artists heard once each: nobody is played enough to anchor a mix
        once = dailymix.Listening([track(f"x{i}", f"Artist {i}") for i in range(12)], [], [])
        self.assertEqual(dailymix.build_mixes(TODAY, once, radio), [])
        self.assertEqual(radio.calls, [])

    def test_the_number_of_mixes_grows_with_the_history_up_to_six(self):
        for artists, songs, expected in ((2, 5, 1), (4, 5, 2), (8, 5, 4), (9, 10, 6)):
            radio = FakeRadio()
            mixes = dailymix.build_mixes(TODAY, library(artists, songs), radio)
            self.assertEqual(len(mixes), expected, (artists, songs))
            self.assertEqual(len(radio.calls), expected)
            self.assertEqual([m["number"] for m in mixes], list(range(1, expected + 1)))

    def test_anchors_are_the_artists_played_most_and_only_youtube_songs_count(self):
        data = library(3, songs=10)
        data.history += [track(f"sp{i}", "Imported", uri=f"sp:track:{i}") for i in range(20)]
        data.plays = [(t, 9 if t["artists"] == "Anchor 2" else n) for t, n in data.plays]
        mixes = dailymix.build_mixes(TODAY, data, FakeRadio())
        self.assertEqual([m["artists"][0] for m in mixes], ["Anchor 2", "Anchor 0", "Anchor 1"])
        uris = [t["uri"] for m in mixes for t in m["tracks"]]
        self.assertTrue(all(u.startswith("yt:track:") for u in uris))

    def test_mixes_blend_familiar_and_new_songs_in_sizes_of_20_to_50(self):
        data = library(4, songs=10)
        known = {t["uri"] for t in data.familiar()}
        for mix in dailymix.build_mixes(TODAY, data, FakeRadio(lambda s: radio_tracks(s, 60))):
            tracks = mix["tracks"]
            self.assertTrue(20 <= len(tracks) <= 50, len(tracks))
            familiar = [t["uri"] in known for t in tracks]
            self.assertTrue(any(familiar) and not all(familiar))
            self.assertLessEqual(sum(familiar) / len(tracks), 0.4)
            self.assertFalse(any(all(familiar[i:i + 3]) for i in range(len(familiar) - 2)))
            anchor = mix["artists"][0]
            self.assertIn(anchor, tracks[0]["artists"])  # it starts from the anchor's song
            self.assertLessEqual(sum(anchor in t["artists"] for t in tracks), len(tracks) // 3)
            self.assertGreaterEqual(len(mix["artists"]), 2)
            self.assertEqual(len(mix["covers"]), 4)

    def test_no_song_is_in_two_mixes_even_when_radios_overlap(self):
        shared = [track(f"shared-{i}", "Shared") for i in range(20)]
        radio = FakeRadio(lambda s: shared + radio_tracks(s) + shared)
        mixes = dailymix.build_mixes(TODAY, library(6), radio)
        uris = [t["uri"] for m in mixes for t in m["tracks"]]
        self.assertEqual(len(mixes), 3)
        self.assertEqual(len(uris), len(set(uris)))

    def test_an_artist_with_a_comma_in_the_name_is_one_artist(self):
        tyler = "Tyler, The Creator"
        self.assertEqual(dailymix.artist_names(track("t1", tyler, "Kali Uchis")), [tyler, "Kali Uchis"])
        data = library(1, songs=10)
        data.history += [track(f"t{i}", tyler) for i in range(10)]
        data.plays += [(track(f"t{i}", tyler), 9) for i in range(10)]
        mixes = dailymix.build_mixes(TODAY, data, FakeRadio())
        self.assertEqual(mixes[0]["artists"][0], tyler)
        self.assertNotIn("Tyler", [a for m in mixes for a in m["artists"]])

    def test_a_radio_that_repeats_the_next_artist_moves_on_to_another(self):
        def radio(seed):
            overlap = [track(f"o{i}", "Anchor 1") for i in range(8)] if seed.startswith("a0-") else []
            return overlap + radio_tracks(seed)
        mixes = dailymix.build_mixes(TODAY, library(4), FakeRadio(radio), max_mixes=3)
        self.assertEqual([m["artists"][0] for m in mixes[:2]], ["Anchor 0", "Anchor 2"])

    def test_the_same_day_gives_the_same_mixes_and_the_next_day_other_seeds(self):
        data = library(4)
        first, again, tomorrow = FakeRadio(), FakeRadio(), FakeRadio()
        mixes = dailymix.build_mixes(TODAY, data, first)
        self.assertEqual(mixes, dailymix.build_mixes(TODAY, data, again))
        self.assertNotEqual(first.calls, [])
        next_day = dailymix.build_mixes(TOMORROW, data, tomorrow)
        self.assertTrue(all(a != b for a, b in zip(first.calls, tomorrow.calls)))
        self.assertNotEqual([t["uri"] for t in mixes[0]["tracks"]], [t["uri"] for t in next_day[0]["tracks"]])

    def test_a_radio_with_too_few_new_songs_makes_no_mix(self):
        data = library(2)
        self.assertEqual(dailymix.build_mixes(TODAY, data, FakeRadio(lambda s: radio_tracks(s, 5))), [])
        self.assertEqual(dailymix.build_mixes(TODAY, data, FakeRadio(lambda s: data.history)), [])

    def test_the_card_names_the_mix_and_its_main_artists_in_the_interface_language(self):
        mix = dailymix.build_mixes(TODAY, library(2), FakeRadio())[0]
        mix["artists"] = ["A", "B", "C", "D"]
        try:
            card = dailymix.card(mix)
            self.assertEqual((card["name"], card["subtitle"]), ("Daily Mix 1", "A, B, C and more"))
            self.assertEqual(card["uri"], f"senada:dailymix:{TODAY.isoformat()}-1")
            i18n.set_language("id")
            card = dailymix.card(mix)
            self.assertEqual((card["name"], card["subtitle"]), ("Mix Harian 1", "A, B, C dan lainnya"))
        finally:
            i18n.set_language("en")
        mix["artists"] = ["A", "B"]
        self.assertEqual(dailymix.subtitle(mix), "A, B")


@unittest.skipIf(dailymix is None, "PySide6 is not installed")
class KeptForTheDay(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "daily_mixes.json"
        self.reads = 0
        self.data = library(4)

    def tearDown(self):
        self.dir.cleanup()

    def repo(self, radio):
        def listening():
            self.reads += 1
            return self.data
        return dailymix.DailyMixRepository(dailymix.DailyMixStore(self.path), listening, radio)

    def saved(self):
        return json.loads(self.path.read_text())

    def test_mixes_are_made_once_a_day_and_again_the_next_day(self):
        radio = FakeRadio()
        mixes = self.repo(radio).refresh(TODAY)
        self.assertEqual(len(mixes), 2)
        self.assertEqual(self.repo(radio).refresh(TODAY), mixes)
        self.assertEqual((len(radio.calls), self.reads), (2, 1))  # the file, not the history or the network
        self.assertEqual(self.repo(radio).cached(), mixes)
        tomorrow = self.repo(radio).refresh(TOMORROW)
        self.assertEqual(len(radio.calls), 4)
        self.assertTrue(all(m["date"] == TOMORROW.isoformat() for m in tomorrow))
        self.assertEqual(self.saved()["radios"], {})  # the radios are not kept past a finished day

    def test_a_network_failure_keeps_yesterdays_mixes_and_does_not_use_up_the_day(self):
        yesterday = self.repo(FakeRadio()).refresh(TODAY)
        for _ in range(4):
            self.assertEqual(self.repo(offline).refresh(TOMORROW), yesterday)
            self.assertEqual(self.saved()["radioCalls"], 0)
        self.assertEqual(self.repo(FakeRadio()).cached(), yesterday)
        recovered = self.repo(FakeRadio()).refresh(TOMORROW)
        self.assertEqual([m["date"] for m in recovered], [TOMORROW.isoformat()] * 2)

    def test_a_first_failure_saves_no_mixes_and_the_next_try_builds_them(self):
        self.assertEqual(self.repo(offline).refresh(TODAY), [])
        self.assertEqual(self.saved()["mixes"], [])
        self.assertEqual(len(self.repo(FakeRadio()).refresh(TODAY)), 2)

    def test_radios_that_arrived_before_a_failure_are_not_asked_for_again(self):
        calls = []

        def flaky(vid):
            calls.append(vid)
            if len(calls) == 2:
                return offline(vid)
            return radio_tracks(vid)
        self.assertEqual(self.repo(flaky).refresh(TODAY), [])
        self.assertEqual(self.saved()["radioCalls"], 1)
        retry = FakeRadio()
        self.assertEqual(len(self.repo(retry).refresh(TODAY)), 2)
        self.assertEqual(retry.calls, [calls[1]])

    def test_asking_too_often_keeps_its_count_until_the_day_is_used_up(self):
        calls = []

        def refused(vid):
            calls.append(vid)
            return too_often(vid)
        for _ in range(dailymix.RADIO_CALLS_PER_DAY + 3):
            self.assertEqual(self.repo(refused).refresh(TODAY), [])
        self.assertEqual(len(calls), dailymix.RADIO_CALLS_PER_DAY)
        self.assertEqual(self.saved()["radioCalls"], dailymix.RADIO_CALLS_PER_DAY)
        self.assertEqual(len(self.repo(FakeRadio()).refresh(TOMORROW)), 2)  # a new day, new calls

    def test_too_little_history_clears_old_mixes(self):
        self.repo(FakeRadio()).refresh(TODAY)
        self.data = library(1, songs=3)
        self.assertEqual(self.repo(FakeRadio()).refresh(TOMORROW), [])
        self.assertEqual(self.saved()["mixes"], [])

    def test_a_damaged_file_is_made_again(self):
        self.path.write_text("{not json")
        self.assertEqual(len(self.repo(FakeRadio()).refresh(TODAY)), 2)
        data = self.saved()
        data["mixes"][1]["tracks"].append(data["mixes"][0]["tracks"][0])  # a song in two mixes
        self.path.write_text(json.dumps(data))
        self.assertEqual(self.repo(FakeRadio()).cached(), [])


@unittest.skipIf(dailymix is None, "PySide6 is not installed")
class AsAPage(unittest.TestCase):
    def test_a_mix_opens_and_plays_like_a_playlist_until_the_next_days_mixes_replace_it(self):
        manager = dailymix.DailyMixes.__new__(dailymix.DailyMixes)  # no Qt parts needed for pages
        manager._mixes = dailymix.build_mixes(TODAY, library(2), FakeRadio())
        catalog = Catalog(store=None)
        catalog.dailymixes = manager
        cid = f"{TODAY.isoformat()}-1"
        page = catalog.load("dailymix", cid)
        self.assertEqual((page["kind"], page["name"], page["playUri"]), ("dailymix", "Daily Mix 1", f"senada:dailymix:{cid}"))
        self.assertEqual(page["tracks"], manager._mixes[0]["tracks"])
        self.assertEqual(catalog.tracks_for(f"senada:dailymix:{cid}"), page["tracks"])
        with self.assertRaises(LookupError):
            catalog.load("dailymix", f"{TOMORROW.isoformat()}-1")

    def test_play_counts_of_youtube_songs_come_from_the_play_log(self):
        with tempfile.TemporaryDirectory() as temp:
            log = PlayLog(Path(temp) / "plays.db")
            now = time.time()
            for at, t in ((now, track("a", "A")), (now - 10, track("a", "A")), (now, track("b", "B")),
                          (now, track("x", "X", uri="local:file:/x.mp3")), (now - 40 * 86400, track("old", "O"))):
                log.add(t, 60_000, at)
            plays = log.track_plays(now - dailymix.PLAY_WINDOW, 10)
            log.close()
        self.assertEqual([(t["uri"], t["artists"], n) for t, n in plays], [("yt:track:a", "A", 2), ("yt:track:b", "B", 1)])


HOME_SCRIPT = r'''
import json
import sys
import time
import traceback
import uuid

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest

from senada import dailymix, engine, instance, main, ytmusic

instance_name = "senada-test-" + uuid.uuid4().hex
instance.server_name = lambda: instance_name
engine.AudioEngine._start_mpv = lambda self: None
main.Player.start = lambda self: None
main.Updater.check = lambda *args: None
ytmusic.home = lambda: []
mixes = json.loads(sys.argv[1])
if mixes:
    dailymix.DAILY_MIX_FILE.parent.mkdir(parents=True, exist_ok=True)
    dailymix.DAILY_MIX_FILE.write_text(json.dumps({"mixes": mixes}))
set_window = main.Session.set_window

def install_smoke(session, window):
    set_window(session, window)
    shell = window.findChild(QObject, "shell")

    def visual_items(item, prefix):
        if item.metaObject().className().startswith(prefix):
            yield item
        for child in item.childItems():
            yield from visual_items(child, prefix)

    def wait_for(condition, message):
        deadline = time.monotonic() + 4
        while not condition():
            assert time.monotonic() < deadline, message
            QTest.qWait(25)

    def verify():
        try:
            home = next(visual_items(shell, "HomePage_QML"))
            shelf = home.findChild(QObject, "dailyMixShelf")
            assert shelf is not None
            if not mixes:
                QTest.qWait(300)
                assert not shelf.property("visible"), "the shelf shows without mixes"
                print("NO_SHELF_OK")
            else:
                verify_shelf(shelf)
        except Exception:
            traceback.print_exc()
            QGuiApplication.exit(1)
        else:
            session.quit()

    def verify_shelf(shelf):
        wait_for(lambda: shelf.property("visible"), "the Daily Mix shelf did not show")
        cards = lambda: [c for c in visual_items(shelf, "MixCard") if c.property("visible")]
        wait_for(lambda: len(cards()) == len(mixes), "not every mix has a card")
        names = sorted(c.property("item").toVariant()["name"] if hasattr(c.property("item"), "toVariant")
                       else c.property("item")["name"] for c in cards())
        assert names == [f"Daily Mix {i + 1}" for i in range(len(mixes))], names
        shell.navigate("dailymix", mixes[0]["date"] + "-1", False)
        wait_for(lambda: any(True for _ in visual_items(shell, "CollectionPage_QML")), "the mix did not open")
        page = next(visual_items(shell, "CollectionPage_QML"))
        wait_for(lambda: not page.property("loading"), "the mix page did not load")
        info = page.property("info")
        info = info.toVariant() if hasattr(info, "toVariant") else info
        assert info.get("kind") == "dailymix" and len(info["tracks"]) == len(mixes[0]["tracks"]), info
        print("SHELF_OK")

    QTimer.singleShot(100, verify)

main.Session.set_window = install_smoke
main.main()
'''


@unittest.skipIf(dailymix is None, "PySide6 is not installed")
class OnHome(unittest.TestCase):
    def run_home(self, mixes):
        with tempfile.TemporaryDirectory() as temp:
            return subprocess.run(
                [sys.executable, "-c", HOME_SCRIPT, json.dumps(mixes)],
                cwd=Path(__file__).resolve().parent.parent,
                env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software",
                     "XDG_CONFIG_HOME": temp, "XDG_CACHE_HOME": temp, "APPDATA": temp, "LOCALAPPDATA": temp},
                capture_output=True, text=True, timeout=30,
            )

    def check(self, result, marker):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(marker, result.stdout, result.stdout + result.stderr)
        for message in ("TypeError", "ReferenceError", "Binding loop", "is not a type"):
            self.assertNotIn(message, result.stderr)

    def test_home_shows_a_card_for_each_of_todays_mixes_and_opens_one(self):
        mixes = dailymix.build_mixes(datetime.date.today(), library(4), FakeRadio())
        for mix in mixes:  # no covers to download in the test
            mix["covers"] = []
            mix["image"] = mix["imageSmall"] = mix["imageLarge"] = ""
            for t in mix["tracks"]:
                t["image"] = ""
        self.check(self.run_home(mixes), "SHELF_OK")

    def test_home_has_no_shelf_without_mixes(self):
        self.check(self.run_home([]), "NO_SHELF_OK")


if __name__ == "__main__":
    unittest.main()
