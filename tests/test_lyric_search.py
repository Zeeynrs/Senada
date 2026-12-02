"""Offline tests for senada.lyric_search, Search → Lyrics (run: python -m unittest discover tests)."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    from senada import lyric_search as ls
except ImportError:  # PySide6 not installed
    ls = None

SONG = {"synced": True, "lines": [
    {"t": 0, "text": "Is this the real life?"},
    {"t": 5000, "text": "Is this just fantasy?"},
    {"t": 9000, "text": "Caught in a landslide,"},
    {"t": 12500, "text": "No escape from reality"},
    {"t": 17000, "text": "Open your eyes"},
]}
PLAIN = {"synced": False, "lines": [{"t": 0, "text": "Kau begitu sempurna"}, {"t": 0, "text": "Di mataku, kau begitu indah"}]}


def track(name, artists, uri="", ms=0, **extra):
    return {"uri": uri, "name": name, "artists": artists, "album": "", "durationMs": ms, **extra}


def hit(name, artists, origin, score=1.0, playable=False, time_ms=-1, line="a line", ms=200000):
    t = track(name, artists, "yt:track:" + name if playable else "", ms)
    match = {"score": score, "line": line, "lineSegments": [], "context": "", "contextSegments": [],
             "contextAfter": True, "timeMs": time_ms}
    return ls.make_hit(t, {}, match, origin, playable)


def shown(segments):
    """The words picked out of a line, as "[word]"."""
    return "".join("[" + s["text"] + "]" if s["hit"] else s["text"] for s in segments)


@unittest.skipIf(ls is None, "PySide6 is not installed")
class Normalize(unittest.TestCase):
    def test_case_punctuation_and_accents_are_ignored(self):
        self.assertEqual(ls.normalize("Déjà  Vu, MON amour!"), "deja vu mon amour")

    def test_apostrophes_join_the_word(self):
        self.assertEqual(ls.normalize("Don’t ask me, I'll never tell"), "dont ask me ill never tell")

    def test_quotes_around_the_words_are_dropped(self):
        self.assertEqual(ls.unquote('  "i threw a wish in the well" '), "i threw a wish in the well")
        self.assertEqual(ls.unquote("“caught in a landslide”"), "caught in a landslide")
        self.assertEqual(ls.unquote("no quotes here"), "no quotes here")


@unittest.skipIf(ls is None, "PySide6 is not installed")
class MatchLyrics(unittest.TestCase):
    def test_a_line_word_for_word(self):
        found = ls.match_lyrics("caught in a landslide", SONG)
        self.assertEqual(found["score"], 1.0)
        self.assertEqual(found["line"], "Caught in a landslide,")
        self.assertEqual(found["timeMs"], 9000)
        self.assertEqual(shown(found["lineSegments"]), "[Caught in a landslide,]")
        self.assertEqual((found["context"], found["contextAfter"]), ("No escape from reality", True))

    def test_words_running_over_into_the_next_line(self):
        found = ls.match_lyrics("landslide no escape", SONG)
        self.assertEqual(found["line"], "Caught in a landslide,")
        self.assertEqual(shown(found["lineSegments"]), "Caught in a [landslide,]")
        self.assertEqual(shown(found["contextSegments"]), "[No escape] from reality")

    def test_small_typos_and_other_punctuation(self):
        found = ls.match_lyrics("CAUGHT in a landslde no escpe", SONG)
        self.assertIsNotNone(found)
        self.assertGreaterEqual(found["score"], ls.MIN_SCORE)
        self.assertLess(found["score"], 1.0)  # an exact line still ranks above it
        self.assertEqual(found["timeMs"], 9000)

    def test_words_that_are_not_in_the_song(self):
        self.assertIsNone(ls.match_lyrics("never gonna give you up", SONG))
        self.assertIsNone(ls.match_lyrics("", SONG))
        self.assertIsNone(ls.match_lyrics("anything", None))

    def test_a_short_word_is_not_a_typo_of_another(self):
        self.assertEqual(ls._close("real", "real"), 1.0)
        self.assertEqual(ls._close("is", "it"), 0.0)
        self.assertEqual(ls._close("landslde", "landslide"), ls.TYPO_WEIGHT)
        self.assertEqual(ls._close("escape", "reality"), 0.0)

    def test_the_last_line_shows_the_one_before_it(self):
        found = ls.match_lyrics("open your eyes", SONG)
        self.assertEqual((found["context"], found["contextAfter"]), ("No escape from reality", False))

    def test_lyrics_without_timing_have_no_time(self):
        found = ls.match_lyrics("kau begitu sempurna di mataku", PLAIN)
        self.assertEqual(found["timeMs"], -1)
        self.assertEqual(found["line"], "Kau begitu sempurna")
        self.assertEqual(shown(found["contextSegments"]), "[Di mataku,] kau begitu indah")

    def test_the_best_line_is_chosen(self):
        lyrics = {"synced": True, "lines": [{"t": 1000, "text": "is this the"}, {"t": 2000, "text": "is this the real life"}]}
        self.assertEqual(ls.match_lyrics("is this the real life", lyrics)["timeMs"], 2000)

    def test_scripts_without_spaces(self):
        lyrics = {"synced": True, "lines": [{"t": 3000, "text": "我爱你中国"}]}
        self.assertEqual(ls.match_lyrics("爱你中国", lyrics)["timeMs"], 3000)

    def test_missing_short_words_can_rule_out_a_song_before_typo_checks(self):
        with mock.patch.object(ls, "_within", wraps=ls._within) as distance:
            self.assertIsNone(ls.match_lyrics("fought to go by me", SONG))
        distance.assert_not_called()

    def test_all_the_words_can_have_typos(self):
        found = ls.match_lyrics("faught landslida", {
            "lines": [{"text": "Caught landslide"}],
        })
        self.assertEqual((found["score"], shown(found["lineSegments"])), (0.8, "[Caught landslide]"))

    def test_ascii_and_unicode_normalization_give_the_same_match(self):
        query = "CAUGHT in a landslde no escpe"
        with_unicode = {**SONG, "lines": [*SONG["lines"], {"text": "…"}]}
        self.assertEqual(ls.match_lyrics(query, SONG), ls.match_lyrics(query, with_unicode))


@unittest.skipIf(ls is None, "PySide6 is not installed")
class Rank(unittest.TestCase):
    def test_the_same_song_from_several_sources_is_shown_once(self):
        found = ls.rank([hit("Bohemian Rhapsody", "Queen", "lrclib"),
                         hit("Bohemian Rhapsody (Remastered 2011)", "Queen, David Bowie", "netease"),
                         hit("Bohemian Rhapsody", "Pentatonix", "ytmusic", playable=True)])
        self.assertEqual([(h["name"], h["artists"]) for h in found],
                         [("Bohemian Rhapsody", "Pentatonix"), ("Bohemian Rhapsody", "Queen")])

    def test_a_copy_that_can_play_lends_its_track(self):
        found = ls.rank([hit("Song", "Band", "lrclib", time_ms=40000), hit("Song", "Band", "ytmusic", 0.8, playable=True)])
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]["origin"], found[0]["timeMs"]), ("lrclib", 40000))
        self.assertEqual(found[0]["track"]["uri"], "yt:track:Song")

    def test_a_copy_with_timing_lends_it_for_the_same_line(self):
        found = ls.rank([hit("Song", "Band", "download", playable=True), hit("Song", "Band", "lrclib", time_ms=30000)])
        self.assertEqual((found[0]["origin"], found[0]["timeMs"]), ("download", 30000))

    def test_better_matches_first_and_this_computer_wins_a_tie(self):
        found = ls.rank([hit("A", "x", "lrclib", 0.7), hit("B", "y", "lrclib", 1.0),
                         hit("C", "z", "file", 1.0, playable=True)])
        self.assertEqual([h["name"] for h in found], ["C", "B", "A"])

    def test_at_most_the_limit(self):
        self.assertEqual(len(ls.rank([hit(f"Song {i}", "x", "lrclib") for i in range(40)])), ls.MAX_RESULTS)


@unittest.skipIf(ls is None, "PySide6 is not installed")
class LocalLyrics(unittest.TestCase):
    def test_lyrics_on_this_computer(self):
        entries = [(track("Bohemian Rhapsody", "Queen", "local:file:/m/q.flac", 355000), SONG, "file"),
                   (track("Sempurna", "Andra", "yt:track:abc", 269000), PLAIN, "download")]
        found = ls.search_local("no escape from reality", entries)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["track"]["uri"], "local:file:/m/q.flac")
        self.assertTrue(found[0]["local"])
        self.assertEqual(found[0]["timeMs"], 12500)

    def test_local_lyrics_reuse_tokens_and_use_the_current_timing_and_text(self):
        song = track("Cache test", "Queen", "local:file:/m/cache.flac")
        data = {"synced": True, "lines": [{"t": 1000, "text": "Open your eyes"}]}
        first = ls.match_lyrics("open your eyes", data)
        self.assertEqual(ls.search_local("open your eyes", [(song, data, "file")])[0]["timeMs"], first["timeMs"])

        data = {"synced": True, "lines": [{"t": 2000, "text": "Open your eyes"}]}
        with mock.patch.object(ls, "_PreparedLyrics", wraps=ls._PreparedLyrics) as prepare:
            found, = ls.search_local("open your eyes", [(song, data, "file")])
        self.assertEqual(found["timeMs"], 2000)
        self.assertEqual(found["lineSegments"], first["lineSegments"])
        prepare.assert_not_called()

        data["lines"][0]["text"] = "Close your eyes"
        self.assertEqual(ls.search_local("open your eyes please", [(song, data, "file")]), [])
        found, = ls.search_local("close your eyes", [(song, data, "file")])
        self.assertEqual(shown(found["lineSegments"]), "[Close your eyes]")

    def test_downloads_local_files_and_songs_played_lately_are_searched(self):
        with tempfile.TemporaryDirectory() as folder:
            song = Path(folder) / "Queen - Bohemian Rhapsody.flac"
            song.write_bytes(b"")
            song.with_suffix(".lrc").write_text("[00:09.00]Caught in a landslide\n[00:12.50]No escape from reality\n")
            from senada.localfiles import LocalFiles
            files = LocalFiles.__new__(LocalFiles)  # just its lyrics_for(), no settings or scan
            reads = []
            local = track("Bohemian Rhapsody", "Queen", "local:file:" + str(song), 355000)
            files.tracks = lambda: [local]
            files.lyrics_for = lambda uri: reads.append(uri) or LocalFiles.lyrics_for(files, uri)

            downloads = mock.Mock()
            downloads.tracks.return_value = [track("Sempurna", "Andra", "yt:track:abc", 269000)]
            downloads.lyrics_for.return_value = PLAIN
            lyrics_ = mock.Mock()
            lyrics_.recent.return_value = [("yt:track:xyz", SONG), ("yt:track:gone", SONG)]
            store = mock.Mock()
            store.history.return_value = [track("Bohemian Rhapsody", "Queen (Live)", "yt:track:xyz")]

            search = ls.LyricSearch(Worker(), mock.Mock(), downloads=downloads, localfiles=files,
                                    lyrics_=lyrics_, store=store)
            entries = search._recent_entries() + search._disk_entries()
            self.assertEqual([(e[0]["uri"], e[2]) for e in entries],
                             [("yt:track:xyz", "recent"), ("yt:track:abc", "download"), ("local:file:" + str(song), "file")])
            self.assertEqual(entries[2][1]["source"], "file")
            search._disk_entries()
            self.assertEqual(len(reads), 1)  # read again only when the file changes


@unittest.skipIf(ls is None, "PySide6 is not installed")
class LooksLikeLyric(unittest.TestCase):
    RESULTS = {"artists": [{"name": "Carly Rae Jepsen"}], "tracks": [{"name": "Call Me Maybe", "artists": "Carly Rae Jepsen"}]}

    def test_in_quotes(self):
        self.assertTrue(ls.looks_like_lyric('"i threw a wish"'))
        self.assertTrue(ls.looks_like_lyric("“kau begitu sempurna”"))
        self.assertFalse(ls.looks_like_lyric('"hello"'))  # one word says too little

    def test_long_and_naming_no_artist(self):
        self.assertTrue(ls.looks_like_lyric("i threw a wish in the well", self.RESULTS))

    def test_not_before_the_normal_search_answered(self):
        self.assertFalse(ls.looks_like_lyric("i threw a wish in the well", None))

    def test_short_searches_are_names(self):
        self.assertFalse(ls.looks_like_lyric("call me maybe", self.RESULTS))
        self.assertFalse(ls.looks_like_lyric("queen bohemian", {}))

    def test_an_artist_in_the_search(self):
        self.assertFalse(ls.looks_like_lyric("call me maybe by carly rae jepsen", self.RESULTS))

    def test_a_song_title_typed_out(self):
        results = {"artists": [], "tracks": [{"name": "Is This the Real Life (Official Video)", "artists": "Emery"}]}
        self.assertFalse(ls.looks_like_lyric("is this the real life", results))  # also short
        results["tracks"][0]["name"] = "I Will Always Love You Forever And Ever"
        self.assertFalse(ls.looks_like_lyric("i will always love you forever and ever", results))

    def test_links_never(self):
        self.assertFalse(ls.looks_like_lyric('"https://open.spotify.com/playlist/abc def ghi"'))
        self.assertFalse(ls.looks_like_lyric("music.youtube.com/watch?v=abc and some more words", {}))


@unittest.skipIf(ls is None, "PySide6 is not installed")
class StartPosition(unittest.TestCase):
    def test_a_little_before_the_line(self):
        h = {"timeMs": 60000, "lyricsMs": 200000}
        self.assertEqual(ls.start_position(h, {"durationMs": 201000}), 60000 - ls.LEAD_MS)
        self.assertEqual(ls.start_position(h), 60000 - ls.LEAD_MS)  # length of the song not known yet

    def test_a_line_near_the_start_plays_from_the_beginning(self):
        self.assertEqual(ls.start_position({"timeMs": 5000, "lyricsMs": 0}), 0)
        self.assertEqual(ls.start_position({"timeMs": 0}), 0)

    def test_lyrics_without_timing(self):
        self.assertEqual(ls.start_position({"timeMs": -1, "lyricsMs": 200000}, {"durationMs": 200000}), 0)

    def test_another_cut_of_the_song(self):
        # a music video with a long intro: the line would be sung somewhere else
        self.assertEqual(ls.start_position({"timeMs": 60000, "lyricsMs": 200000}, {"durationMs": 245000}), 0)


class Worker:
    """Runs the job at once, on this thread."""
    def run(self, fn, ok=None, err=None):
        try:
            result = fn()
        except Exception as e:
            if err:
                err(e)
        else:
            if ok:
                ok(result)


@unittest.skipIf(ls is None, "PySide6 is not installed")
class Online(unittest.TestCase):
    YT = track("Bohemian Rhapsody", "Queen", "yt:track:fJ9rUzIMcZQ", 355000, id="fJ9rUzIMcZQ")
    OTHER = track("Landslide", "Fleetwood Mac", "yt:track:WM7-PYtXtJM", 199000, id="WM7-PYtXtJM")
    LANDSLIDE = {"synced": True, "lines": [{"t": 20000, "text": "I took my love and I took it down"}]}

    def setUp(self):
        ls._lyrics_cache.clear()

    def search(self, lrclib=(), netease=(), yt=(), lyrics_of=None):
        def source(value):
            def fn(*_):
                if isinstance(value, Exception):
                    raise value
                return list(value)
            return fn
        with mock.patch.object(ls, "lrclib_candidates", source(lrclib)), \
                mock.patch.object(ls, "netease_candidates", source(netease)), \
                mock.patch.object(ls.ytmusic, "search_tracks", source(yt)), \
                mock.patch.object(ls, "lyrics_of", lyrics_of or (lambda t: None)):
            return ls.rank(ls.search_online("caught in a landslide"))

    def test_a_youtube_music_song_counts_once_its_lyrics_hold_the_words(self):
        lyrics = {"Bohemian Rhapsody": SONG, "Landslide": self.LANDSLIDE}
        found = self.search(yt=[self.YT, self.OTHER], lyrics_of=lambda t: lyrics[t["name"]])
        self.assertEqual([h["name"] for h in found], ["Bohemian Rhapsody"])
        self.assertEqual((found[0]["track"]["uri"], found[0]["timeMs"]), ("yt:track:fJ9rUzIMcZQ", 9000))

    def test_netease_finds_it_and_lrclib_tells_when_it_is_sung(self):
        netease = [(track("Bohemian Rhapsody", "Queen", ms=354000), {"synced": False, "lines": [{"t": 0, "text": "caught in a landslide"}]})]
        found = self.search(netease=netease, lyrics_of=lambda t: SONG)
        self.assertEqual((found[0]["origin"], found[0]["timeMs"], found[0]["track"]), ("netease", 9000, {}))

    def test_netease_alone_still_shows_the_line(self):
        netease = [(track("Bohemian Rhapsody", "Queen", ms=354000), {"synced": False, "lines": [{"t": 0, "text": "caught in a landslide"}]})]
        found = self.search(netease=netease)
        self.assertEqual((found[0]["line"], found[0]["timeMs"]), ("caught in a landslide", -1))

    def test_lrclib_records_come_with_their_lyrics_and_borrow_the_upload(self):
        found = self.search(lrclib=[(track("Bohemian Rhapsody", "Queen", ms=354000), SONG)], yt=[self.YT],
                            lyrics_of=lambda t: self.fail("no need to look its lyrics up"))
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]["origin"], found[0]["track"]["uri"]), ("lrclib", "yt:track:fJ9rUzIMcZQ"))

    def test_one_source_down(self):
        found = self.search(lrclib=OSError("down"), netease=ValueError("bad"), yt=[self.YT], lyrics_of=lambda t: SONG)
        self.assertEqual(len(found), 1)

    def test_every_source_down(self):
        with self.assertRaises(OSError):
            self.search(lrclib=OSError("down"), netease=OSError("down"), yt=OSError("down"))

    def test_lrclib_and_netease_answers_are_read(self):
        record = {"trackName": "Bohemian Rhapsody", "artistName": "Queen", "albumName": "A Night at the Opera",
                  "duration": 354.3, "syncedLyrics": "[00:09.00]Caught in a landslide", "instrumental": False}
        with mock.patch.object(ls.lyrics, "_get_json", return_value=[record, {**record, "instrumental": True}]) as get:
            (t, data), = ls.lrclib_candidates("caught in a landslide")
        self.assertIn("q=caught+in+a+landslide", get.call_args[0][0])
        self.assertEqual((t["name"], t["durationMs"], data["lines"][0]["t"]), ("Bohemian Rhapsody", 354300, 9000))
        song = {"name": "Bohemian Rhapsody", "artists": [{"name": "Queen"}], "album": {"name": "Opera"},
                "duration": 355000, "lyrics": {"txt": "is this the real life\ncaught in a landslide", "range": []}}
        with mock.patch.object(ls.lyrics, "_get_json", return_value={"result": {"songs": [song]}}) as get:
            (t, data), = ls.netease_candidates("caught in a landslide")
        self.assertIn(b"type=1006", get.call_args[0][2])
        self.assertEqual((t["artists"], data["lines"][1]["text"]), ("Queen", "caught in a landslide"))


@unittest.skipIf(ls is None, "PySide6 is not installed")
class Playing(unittest.TestCase):
    def make(self, ranked):
        player, resolver = mock.Mock(), mock.Mock()
        resolver.candidates.return_value = ranked
        search = ls.LyricSearch(Worker(), player, resolver)
        search._hits = ls.rank([hit("Song", "Band", "lrclib", time_ms=60000, ms=200000),
                                hit("Mine", "Me", "file", playable=True, time_ms=30000)])
        return search, player, resolver

    def test_a_song_on_this_computer_plays_from_the_line(self):
        search, player, resolver = self.make([])
        search.play(ls.song_key("Mine", "Me"))
        played, start = player.play_from.call_args[0]
        self.assertEqual((played["uri"], start), ("yt:track:Mine", 30000 - ls.LEAD_MS))
        resolver.candidates.assert_not_called()

    def test_a_song_found_online_is_matched_on_youtube_music_first(self):
        upload = {**track("Song", "Band", "yt:track:v1", 201000), "match": {"score": 90}}
        search, player, resolver = self.make([upload])
        key = ls.song_key("Song", "Band")
        search.play(key)
        played, start = player.play_from.call_args[0]
        self.assertEqual((played["uri"], start), ("yt:track:v1", 60000 - ls.LEAD_MS))
        self.assertNotIn("match", played)
        self.assertEqual(search.matches[key]["track"]["uri"], "yt:track:v1")
        search.play(key)  # matched once
        self.assertEqual(resolver.candidates.call_count, 1)

    def test_no_upload_good_enough(self):
        search, player, _ = self.make([{**track("Other", "Band", "yt:track:v2"), "match": {"score": 20}}])
        toasts = []
        search.toast.connect(toasts.append)
        key = ls.song_key("Song", "Band")
        search.resolve(key)
        self.assertTrue(search.matches[key]["missing"])
        search.play(key)
        player.play_from.assert_not_called()
        self.assertEqual(len(toasts), 1)


# The Search page with a lyrics search: the Lyrics chip, the offer for a search that looks like a
# line of a song, the results with the words found picked out, and a click playing the song.
UI_SCRIPT = r'''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).parent))  # for senada
from PySide6.QtCore import Property, QObject, QPoint, QPointF, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from PySide6.QtQuick import QQuickItem
from senada import lyric_search as ls

class Library(QObject):
    changed = Signal(); searchFinished = Signal(str, "QVariantMap"); likedChanged = Signal()
    @Property("QVariantMap", constant=True)
    def discover(self): return {"tracks": [], "artists": [], "albums": [], "personal": False, "loading": False, "error": ""}
    @Property("QVariantList", constant=True)
    def suggestions(self): return []
    @Property("QVariantList", constant=True)
    def searchHistory(self): return []
    @Property("QVariantList", constant=True)
    def ownPlaylists(self): return []
    @Property(int, notify=likedChanged)
    def likedRevision(self): return 0
    @Property(int, constant=True)
    def matchThreshold(self): return 70
    @Slot(str, result=bool)
    def isLiked(self, uri): return False
    @Slot(str, result="QVariantMap")
    def localSearch(self, q): return {}
    @Slot(str)
    def search(self, q):
        QTimer.singleShot(10, lambda: self.searchFinished.emit(q, {"tracks": [{"uri": "yt:track:a", "name": "Bohemian Rhapsody", "artists": "Queen"}], "artists": [], "albums": [], "playlists": []}))
    @Slot(str)
    def suggest(self, q): pass
    @Slot("QVariantMap", result=str)
    def songLink(self, t): return ""
    @Slot(bool)
    def refreshDiscover(self, force): pass
    @Slot(str)
    def addSearchHistory(self, q): self.history = q

class Player(QObject):
    stateChanged = Signal()
    @Property("QVariantMap", notify=stateChanged)
    def state(self): return {}
    @Slot(str)
    def addToQueue(self, uri): pass
    @Property(int, notify=stateChanged)
    def partsRevision(self): return 0
    @Slot(str, result=bool)
    def hasParts(self, uri): return False

class Downloads(QObject):
    changed = Signal()
    @Property(int, notify=changed)
    def revision(self): return 0
    @Property(int, notify=changed)
    def progressRevision(self): return 0
    @Slot(str, result=int)
    def stateOf(self, uri): return -2

class Session(QObject):
    @Slot(str)
    def toast(self, t): pass

LINES = {"synced": True, "lines": [{"t": 9000, "text": "Caught in a <landslide> & more,"}, {"t": 12500, "text": "No escape from reality"}]}

class LyricSearch(QObject):
    changed = Signal(); matchesChanged = Signal()
    def __init__(self):
        super().__init__()
        self._results, self._status, self.calls = [], "idle", []
    @Property("QVariantList", notify=changed)
    def results(self): return self._results
    @Property("QVariantMap", notify=matchesChanged)
    def matches(self):
        return {h["key"]: {"track": h["track"], "resolving": not h["track"], "missing": False,
                           "startMs": ls.start_position(h, h["track"] or None)} for h in self._results}
    @Property(str, notify=changed)
    def status(self): return self._status
    @Property(bool, notify=changed)
    def offline(self): return False
    @Slot(str, "QVariantMap", bool, result=bool)
    def looksLikeLyric(self, q, results, searched): return ls.looks_like_lyric(q, dict(results) if searched else None)
    @Slot(str)
    def search(self, q):
        self.calls.append(("search", q))
        m = ls.match_lyrics(ls.unquote(q), LINES)
        self._results = [ls.make_hit({"name": "Bohemian Rhapsody", "artists": "Queen", "durationMs": 355000}, {}, m, "lrclib", False),
                         ls.make_hit({"uri": "local:file:/x.flac", "name": "Mine", "artists": "Me", "durationMs": 200000}, {}, m, "file", True)]
        self._status = "ready"
        self.changed.emit(); self.matchesChanged.emit()
    @Slot(str)
    def resolve(self, key): self.calls.append(("resolve", key))
    @Slot(str)
    def play(self, key): self.calls.append(("play", key))
    @Slot()
    def clear(self): self.calls.append(("clear",))

QQuickStyle.setStyle("Basic")
app = QGuiApplication([])
qml = Path(sys.argv[1])
warnings = []
engine = QQmlEngine()
engine.warnings.connect(lambda ws: warnings.extend(w.toString() for w in ws))
library, player, downloads, session, lyric = Library(), Player(), Downloads(), Session(), LyricSearch()
for name, obj in (("library", library), ("player", player), ("downloads", downloads), ("session", session), ("lyricSearch", lyric)):
    engine.rootContext().setContextProperty(name, obj)
comp = QQmlComponent(engine)
comp.setData(b"import QtQuick\nWindow { width: 1100; height: 900; visible: true; SearchPage { objectName: \"page\"; anchors.fill: parent } }",
             QUrl.fromLocalFile(str(qml / "Wrapper.qml")))
win = comp.create()
assert win is not None, "\n".join(e.toString() for e in comp.errors())
page = win.findChild(QQuickItem, "page")

def tree(item):
    if item is None:
        return []
    out = [item]
    for c in item.childItems():
        out += tree(c)
    return out

def items(cls):
    return [o for o in tree(page) if o.metaObject().className().startswith(cls)]

def visible_chips():
    return [c.property("text") for c in items("Chip") if c.isVisible()]

def verify():
    try:
        field = items("NTextField")[0]
        field.setProperty("text", '"caught in a landslide"')
        QTest.qWait(700)
        chips = visible_chips()
        assert "Lyrics" in chips, chips
        assert any(c.startswith("Search the lyrics for") for c in chips), chips
        page.setProperty("filter", "lyrics")
        QTest.qWait(200)
        assert ("search", '"caught in a landslide"') in lyric.calls, lyric.calls
        assert not any(c.startswith("Search the lyrics for") for c in visible_chips())
        texts = [l.property("text") for l in items("Label_") if l.isVisible()]
        marked = [t for t in texts if "<b>" in (t or "")]
        assert marked and "&lt;landslide&gt;</font></b> &amp; more," in marked[0], marked
        assert "Plays from 0:07" in texts, texts
        assert ("resolve", ls.song_key("Bohemian Rhapsody", "Queen")) in lyric.calls, lyric.calls
        assert "Songs with these words" in texts
        # a click on the line, or on a song not matched yet, plays it (and keeps the search)
        def click(item):
            pos = item.mapToScene(QPointF(4, 4))
            QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, QPoint(int(pos.x()), int(pos.y())))
            QTest.qWait(100)
        key = ls.song_key("Bohemian Rhapsody", "Queen")
        click(next(l for l in items("Label_") if l.isVisible() and "<b>" in (l.property("text") or "")))
        assert lyric.calls[-1] == ("play", key), lyric.calls
        lyric.calls.clear()
        click(next(l for l in items("Label_") if l.isVisible() and l.property("text") == "Bohemian Rhapsody"))
        assert lyric.calls[-1] == ("play", key), lyric.calls
        assert library.history == '"caught in a landslide"', library.history
        # a long search without quotes that names no artist: offered too
        page.setProperty("filter", "all")
        field.setProperty("text", "i threw a wish in the well")
        QTest.qWait(700)
        assert any(c.startswith("Search the lyrics for") for c in visible_chips()), visible_chips()
        field.setProperty("text", "queen bohemian rhapsody live at wembley")
        QTest.qWait(700)
        assert not any(c.startswith("Search the lyrics for") for c in visible_chips()), visible_chips()
        bad = [w for w in warnings if "LyricResults" in w or "SearchPage" in w or "TrackRow" in w]
        assert not bad, bad
        print("LYRIC_SEARCH_UI_OK")
        app.quit()
    except Exception:
        import traceback
        traceback.print_exc()
        print("warnings:", warnings)
        app.exit(1)

QTimer.singleShot(300, verify)
sys.exit(app.exec())
'''


@unittest.skipIf(ls is None, "PySide6 is not installed")
class SearchPageUi(unittest.TestCase):
    def test_lyrics_chip_offer_results_and_click(self):
        qml = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "qml")
        result = subprocess.run(
            [sys.executable, "-c", UI_SCRIPT, qml],
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"},
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr[-3000:])
        self.assertIn("LYRIC_SEARCH_UI_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
