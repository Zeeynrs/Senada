"""Stage 4 tests: playlist reorder/dedupe/sync, M3U import/export, and local files grouping."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    from PySide6.QtCore import QCoreApplication
    from senada import library as lib, localfiles, spotify_import
    from senada.i18n import tr, trn
    from senada.store import LocalStore
    APP = QCoreApplication.instance() or QCoreApplication([])
except ImportError:  # PySide6 not installed
    lib = None


class SyncWorker:
    def run(self, fn, ok, fail):
        try:
            res = fn()
        except Exception as e:  # noqa: BLE001
            fail(e)
        else:
            ok(res)


def make_track(uri, name, artists="Artist", album="Album", duration=180_000, **extra):
    out = {
        "uri": uri,
        "id": uri.split(":")[-1],
        "name": name,
        "artists": artists,
        "album": album,
        "durationMs": duration,
        "explicit": False,
        "imageSmall": "",
        "image": "",
        "imageLarge": "",
    }
    out.update(extra)
    return out


SOURCE = "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"


def songs(*ids):
    return [make_track(f"spotify:track:{i}", f"Song {i}") for i in ids]


@unittest.skipIf(lib is None, "PySide6 is not installed")
class LocalStoreStage4Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.store = LocalStore(self.tmp / "library.json")
        self.pid = self.store.create_playlist("Mix", [
            make_track("yt:track:a", "Alpha"),
            make_track("yt:track:b", "Beta"),
            make_track("yt:track:c", "Gamma"),
        ])

    def test_move_in_playlist(self):
        self.assertTrue(self.store.move_in_playlist(self.pid, 0, 2))
        names = [t["name"] for t in self.store.playlist(self.pid)["tracks"]]
        self.assertEqual(names, ["Beta", "Gamma", "Alpha"])
        self.assertFalse(self.store.move_in_playlist(self.pid, 1, 1))
        self.assertFalse(self.store.move_in_playlist(self.pid, -1, 0))
        self.assertFalse(self.store.move_in_playlist("missing", 0, 1))

    def test_remove_playlist_duplicates_by_uri_and_title_artist(self):
        pid = self.store.create_playlist("Dupes", [
            make_track("yt:track:1", "Song One", "Band A"),
            make_track("yt:track:1", "Song One", "Band A"),                 # exact URI dupe
            make_track("yt:track:99", "  song one ", "band a "),           # normalized title+artist dupe
            make_track("yt:track:2", "Song Two", "Band B"),
        ])
        removed = self.store.remove_playlist_duplicates(pid)
        self.assertEqual(removed, 2)
        kept = [t["uri"] for t in self.store.playlist(pid)["tracks"]]
        self.assertEqual(kept, ["yt:track:1", "yt:track:2"])
        self.assertEqual(self.store.remove_playlist_duplicates(pid), 0)

    def uris(self, pid):
        return [t["uri"].rsplit(":", 1)[-1] for t in self.store.playlist(pid)["tracks"]]

    def test_source_songs_are_added_once_and_the_rest_is_left_alone(self):
        pid = self.store.create_playlist("Mine", songs("a", "b", "c"), source=SOURCE)
        self.store.add_to_playlist(pid, [make_track("yt:track:own", "Own")])
        self.store.move_in_playlist(pid, 2, 0)
        self.store.remove_from_playlist(pid, "spotify:track:b")
        added = self.store.add_source_tracks(pid, songs("a", "b", "c", "d", "e", "e"))
        self.assertEqual([t["id"] for t in added], ["d", "e"])
        self.assertEqual(self.uris(pid), ["c", "a", "own", "d", "e"])
        self.assertEqual(self.store.add_source_tracks(pid, songs("a", "b", "c", "d", "e")), [])

    def test_a_partial_read_forgets_nothing(self):
        pid = self.store.create_playlist("Mine", songs("a", "b", "c"), source=SOURCE)
        self.store.remove_from_playlist(pid, "spotify:track:c")
        self.assertEqual(self.store.add_source_tracks(pid, songs("a")), [])
        added = self.store.add_source_tracks(pid, songs("a", "b", "c", "d"))
        self.assertEqual([t["id"] for t in added], ["d"])

    def test_a_removed_duplicate_stays_out(self):
        tracks = songs("a", "b")
        tracks[1]["name"] = tracks[0]["name"]
        pid = self.store.create_playlist("Mine", tracks, source=SOURCE)
        self.assertEqual(self.store.remove_playlist_duplicates(pid), 1)
        self.assertEqual(self.store.add_source_tracks(pid, tracks), [])

    def test_a_playlist_from_before_the_source_was_remembered(self):
        pid = self.store.create_playlist("Old", songs("a"), source=SOURCE)
        del self.store._data["playlists"][0]["sourceUris"]
        self.assertEqual(len(self.store.add_source_tracks(pid, songs("a", "b"))), 1)  # b comes back once
        self.store.remove_from_playlist(pid, "spotify:track:b")
        self.assertEqual(self.store.add_source_tracks(pid, songs("a", "b")), [])

    def test_an_old_playlist_first_read_in_part_remembers_all_its_songs(self):
        pid = self.store.create_playlist("Old", songs("a", "b"), source=SOURCE)
        del self.store._data["playlists"][0]["sourceUris"]
        self.store.add_source_tracks(pid, songs("a"))
        self.store.remove_from_playlist(pid, "spotify:track:b")
        self.assertEqual(self.store.add_source_tracks(pid, songs("a", "b")), [])

    def test_source_memory_is_saved_and_kept_out_of_the_short_list(self):
        pid = self.store.create_playlist("Mine", songs("a"), source=SOURCE)
        self.store.remove_from_playlist(pid, "spotify:track:a")
        again = LocalStore(self.tmp / "library.json")
        self.assertEqual(again.add_source_tracks(pid, songs("a")), [])
        self.assertNotIn("sourceUris", again.playlists()[0])

    def test_a_deleted_playlist_is_not_made_again(self):
        self.assertIsNone(self.store.add_source_tracks("local-gone", songs("a")))


@unittest.skipIf(lib is None, "PySide6 is not installed")
class M3uTests(unittest.TestCase):
    def test_format_and_parse_m3u_roundtrip(self):
        tracks = [
            make_track("yt:track:abc12345678", "First Song", "Singer A", duration=205_000),
            make_track("local:file:deadbeef", "Local Song", "Singer B", duration=90_000),
        ]
        m3u = lib.format_m3u("Road Trip", tracks, path_lookup=lambda u: "/music/local.mp3" if u.startswith("local:") else None)
        self.assertIn("#EXTM3U", m3u)
        self.assertIn("#PLAYLIST:Road Trip", m3u)
        self.assertIn("#EXTINF:205,Singer A - First Song", m3u)
        self.assertIn("https://music.youtube.com/watch?v=abc12345678", m3u)
        self.assertIn("/music/local.mp3", m3u)

        name, parsed = lib.parse_m3u(m3u)
        self.assertEqual(name, "Road Trip")
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["type"], "yt")
        self.assertEqual(parsed[0]["id"], "abc12345678")
        self.assertEqual(parsed[0]["artists"], "Singer A")
        self.assertEqual(parsed[0]["name"], "First Song")
        self.assertEqual(parsed[0]["durationMs"], 205_000)
        self.assertEqual(parsed[1]["type"], "path")
        self.assertEqual(parsed[1]["path"], "/music/local.mp3")

    def test_parse_m3u_short_youtu_be_and_search_fallback_line(self):
        text = "#EXTM3U\nhttps://youtu.be/xyz98765432\n"
        name, entries = lib.parse_m3u(text)
        self.assertEqual(name, "")
        self.assertEqual(entries[0]["type"], "yt")
        self.assertEqual(entries[0]["id"], "xyz98765432")


@unittest.skipIf(lib is None, "PySide6 is not installed")
class LibraryStage4Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.store = LocalStore(self.tmp / "library.json")
        self.catalog = mock.Mock()
        self.catalog.downloads = mock.Mock()
        self.catalog.downloads.path_for.return_value = None
        self.library = lib.Library(self.store, self.catalog, SyncWorker(), mock.Mock())
        self.toasts = []
        self.created = []
        self.library.toast.connect(self.toasts.append)
        self.library.playlistCreated.connect(self.created.append)

    def test_export_and_import_m3u_with_local_and_yt_entries(self):
        local_mp3 = self.tmp / "track.mp3"
        local_mp3.write_bytes(b"")
        local_uri = localfiles.PREFIX + str(local_mp3)
        tracks = [
            make_track(local_uri, "Locally", "Band", duration=120_000),
            make_track("yt:track:ytid0000001", "Cloudly", "Artist", duration=150_000),
        ]
        out_m3u = self.tmp / "exported"  # extensionless -> should become .m3u8
        with mock.patch.object(lib.localfiles, "path_of", side_effect=lambda u: str(local_mp3) if u == local_uri else None):
            self.library.exportTracksM3u("Weekend", tracks, str(out_m3u))

        exported_file = self.tmp / "exported.m3u8"
        self.assertTrue(exported_file.is_file())
        content = exported_file.read_text(encoding="utf-8")
        self.assertIn("#PLAYLIST:Weekend", content)
        self.assertIn(str(local_mp3), content)

        yt_hit = make_track("yt:track:ytid0000001", "Cloudly", "Artist")
        with mock.patch.object(lib.ytmusic, "track", return_value=yt_hit), \
             mock.patch.object(lib.localfiles, "read_track", return_value=make_track(local_uri, "Locally", "Band")):
            self.library.importM3u(exported_file.as_uri())

        self.assertEqual(len(self.created), 1)
        pl = self.store.playlist(self.created[0])
        self.assertEqual(pl["name"], "Weekend")
        self.assertEqual([t["uri"] for t in pl["tracks"]], [local_uri, "yt:track:ytid0000001"])

    def test_sync_imported_playlist_preserves_existing_artwork_and_match_score(self):
        pid = self.store.create_playlist(
            "Spotify Sync",
            [make_track("sp:track:1", "KeepCover", "Art", imageSmall="http://cover/small", matchScore=91)],
            source="https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M",
        )
        fresh = {
            "tracks": [
                make_track("sp:track:1", "KeepCover", "Art", imageSmall=""),
                make_track("sp:track:2", "Brand New", "Art2"),
            ]
        }
        with mock.patch.object(spotify_import, "fetch", return_value=fresh), \
             mock.patch.object(self.library, "matchTracks"):
            self.library.syncImportedPlaylist(pid)

        pl = self.store.playlist(pid)
        self.assertEqual(len(pl["tracks"]), 2)
        self.assertEqual(pl["tracks"][0]["imageSmall"], "http://cover/small")
        self.assertEqual(pl["tracks"][0]["matchScore"], 91)
        self.assertEqual(pl["tracks"][1]["name"], "Brand New")

    def test_sync_a_playlist_imported_from_deezer(self):
        from senada import import_deezer
        pid = self.store.create_playlist("Deezer Sync", [make_track("deezer:track:1", "Old", "Art")],
                                         source="https://www.deezer.com/playlist/9")
        fresh = {"tracks": [make_track("deezer:track:1", "Old", "Art"), make_track("deezer:track:2", "New", "Art")]}
        with mock.patch.object(import_deezer, "fetch", return_value=fresh) as fetch, \
             mock.patch.object(self.library, "matchTracks"):
            self.library.syncImportedPlaylist(pid)
        fetch.assert_called_once_with("playlist", "9")
        self.assertEqual([t["uri"] for t in self.store.playlist(pid)["tracks"]], ["deezer:track:1", "deezer:track:2"])

    def paste(self, tracks, link=SOURCE, **page):
        info = {"name": "From Spotify", "source": SOURCE, "tracks": tracks, **page}
        with mock.patch.object(spotify_import, "fetch", return_value=info), \
             mock.patch.object(self.library, "_match") as match:
            self.library.importLink(link)
        return match

    def test_pasting_the_link_again_adds_only_the_new_songs(self):
        self.paste(songs("a", "b"))
        pid = self.created[0]
        self.library.renamePlaylist(pid, "Santai")
        self.library.removeFromPlaylist(pid, "spotify:track:a")
        match = self.paste(songs("a", "b", "c"), link=SOURCE + "?si=123")
        self.assertEqual(len(self.store.playlists()), 1)
        pl = self.store.playlist(pid)
        self.assertEqual((pl["name"], [t["id"] for t in pl["tracks"]]), ("Santai", ["b", "c"]))
        self.assertEqual([t["id"] for t in match.call_args.args[0]], ["c"])
        self.assertEqual(self.created, [pid, pid])  # opened again
        self.assertEqual(self.toasts[-1], trn("{n} new song added to “{name}”", "{n} new songs added to “{name}”", 1, name="Santai"))

    def test_pasting_again_without_new_songs(self):
        self.paste(songs("a"))
        match = self.paste(songs("a"))
        self.assertEqual(len(self.store.playlists()), 1)
        match.assert_not_called()
        self.assertEqual(self.toasts[-1], tr("No new songs for “{name}”", name="From Spotify"))

    def test_a_partial_read_is_said_and_cuts_nothing(self):
        self.paste(songs("a", "b", "c"))
        self.paste(songs("a"), complete=False)
        self.assertEqual(len(self.store.playlist(self.created[0])["tracks"]), 3)
        self.assertTrue(self.toasts[-1].endswith(tr("Some new songs may not have been read yet.")))

    def test_an_empty_or_failed_read_changes_nothing(self):
        self.paste(songs("a"))
        before = self.store.snapshot()
        self.paste([])
        with mock.patch.object(spotify_import, "fetch", side_effect=spotify_import.SpotifyImportError("down")):
            self.library.importLink(SOURCE)
        self.assertEqual(self.store.snapshot(), before)
        self.assertEqual(self.toasts[-1], "down")

    def test_the_newest_of_several_is_updated_and_sync_updates_its_own(self):
        old = self.store.create_playlist("Old", songs("a"), source=SOURCE)
        new = self.store.create_playlist("New", songs("a"), source=SOURCE)
        self.paste(songs("a", "b"))
        self.assertEqual([len(self.store.playlist(p)["tracks"]) for p in (old, new)], [1, 2])
        with mock.patch.object(spotify_import, "fetch", return_value={"tracks": songs("c")}), \
             mock.patch.object(self.library, "_match"):
            self.library.syncImportedPlaylist(old)
        self.assertEqual([t["id"] for t in self.store.playlist(old)["tracks"]], ["a", "c"])

    def test_a_deleted_playlist_is_imported_anew(self):
        self.paste(songs("a"))
        self.library.deletePlaylist(self.created[0])
        self.paste(songs("a", "b"))
        self.assertEqual(len(self.store.playlist(self.created[-1])["tracks"]), 2)

    def test_a_playlist_deleted_while_syncing_stays_deleted(self):
        pid = self.store.create_playlist("Mine", songs("a"), source=SOURCE)
        def fetch(*_):
            self.store.delete_playlist(pid)
            return {"tracks": songs("a", "b")}
        with mock.patch.object(spotify_import, "fetch", side_effect=fetch), \
             mock.patch.object(self.library, "_match") as match:
            self.library.syncImportedPlaylist(pid)
        self.assertEqual(self.store.playlists(), [])
        match.assert_not_called()
        self.assertEqual(len(self.toasts), 1)  # only "Syncing…"

    def test_a_youtube_playlist_pasted_again(self):
        link = "https://music.youtube.com/playlist?list=PL1"
        for ids in ("a", "ab"):
            page = {"name": "YT", "source": link, "tracks": [make_track(f"yt:track:{i}", i) for i in ids]}
            with mock.patch.object(lib, "youtube_collection", return_value=page), \
                 mock.patch.object(self.library, "_match"):
                self.library.importLink(link + "&si=9")
        self.assertEqual([p["count"] for p in self.store.playlists()], [2])

    def test_two_reads_of_one_link_at_once_make_one_playlist(self):
        waiting = []
        self.library.worker = mock.Mock(run=lambda fn, ok, fail: waiting.append((fn, ok)))
        page = {"name": "X", "source": SOURCE, "tracks": songs("a", "b")}
        with mock.patch.object(spotify_import, "fetch", return_value=page), \
             mock.patch.object(self.library, "_match"):
            self.library.importLink(SOURCE)
            self.library.importLink(SOURCE)
            results = [(ok, fn()) for fn, ok in waiting]
            for ok, result in results:
                ok(result)
        self.assertEqual([p["count"] for p in self.store.playlists()], [2])

    def test_importing_an_open_page_again_reads_its_source_again(self):
        """The page can be up to ten minutes old (catalog.py keeps it): its source has the newest songs."""
        self.paste(songs("a", "b"))
        page = {"name": "From Spotify", "source": SOURCE, "tracks": songs("a", "b")}
        with mock.patch.object(spotify_import, "fetch", return_value={**page, "tracks": songs("a", "b", "c")}), \
             mock.patch.object(self.library, "_match"):
            self.library.importCollection(page)
        self.assertEqual([p["count"] for p in self.store.playlists()], [3])
        self.assertEqual(self.created, [self.created[0]] * 2)

    def test_importing_an_open_page_again_offline_adds_what_it_shows(self):
        self.paste(songs("a"))
        page = {"name": "From Spotify", "source": SOURCE, "tracks": songs("a", "b")}
        with mock.patch.object(spotify_import, "fetch", side_effect=spotify_import.SpotifyImportError("down")), \
             mock.patch.object(self.library, "_match"):
            self.library.importCollection(page)
        self.assertEqual([p["count"] for p in self.store.playlists()], [2])
        self.assertTrue(self.toasts[-1].endswith(tr("Some new songs may not have been read yet.")))

    def test_importing_an_open_page_for_the_first_time_keeps_what_it_shows(self):
        page = {"name": "From Spotify", "source": SOURCE, "tracks": songs("a", "b")}
        with mock.patch.object(spotify_import, "fetch") as fetch, mock.patch.object(self.library, "_match"):
            self.library.importCollection(page)
        fetch.assert_not_called()
        self.assertEqual([p["count"] for p in self.store.playlists()], [2])

    def paste_pages(self, first, then, pages):
        """Import the link `first`, then paste `then`; `pages`: the songs read from each link."""
        def read(service, kind, sid):
            return self.page_of(pages, lambda link: lib.imports.parse(link) == (service, kind, sid))

        def read_yt(kind, cid):
            return self.page_of(pages, lambda link: lib._yt_link(link, list_first=True) == (kind, cid))
        with mock.patch.object(lib.imports, "fetch", side_effect=read), \
             mock.patch.object(lib, "youtube_collection", side_effect=read_yt), \
             mock.patch.object(self.library, "_match"):
            self.library.importLink(first)
            self.library.importLink(then)

    @staticmethod
    def page_of(pages, matches):
        link, page = next((link, page) for link, page in pages.items() if matches(link))
        if isinstance(page, Exception):
            raise page
        return {"name": "Page", "source": link, **page}

    def ids(self):
        return [[t["id"] for t in self.store.playlist(p["id"])["tracks"]] for p in self.store.playlists()]

    def test_an_apple_playlist_pasted_from_another_country_is_the_same_one(self):
        """Songs can have other ids in another country, so the new songs come from its own link."""
        us, dk = (f"https://music.apple.com/{c}/playlist/mine/pl.u-abc" for c in ("us", "dk"))
        pages = {us: {"tracks": songs("a", "b")}, dk: {"tracks": songs("a", "b-dk")}}
        self.paste_pages(us, dk, pages)
        self.assertEqual(self.ids(), [["a", "b"]])
        self.assertEqual(self.created, [self.created[0]] * 2)
        self.assertEqual(self.toasts[-1], tr("No new songs for “{name}”", name="Page"))

    def test_an_apple_album_is_the_same_in_every_country_but_apples_own_playlists_are_not(self):
        for path, count in (("album/x/12", 1), ("playlist/hits/pl.f4d106", 2)):
            with self.subTest(path):
                before = len(self.store.playlists())
                us, uk = (f"https://music.apple.com/{c}/{path}" for c in ("us", "gb"))
                self.paste_pages(us, uk, {us: {"tracks": songs("a")}, uk: {"tracks": songs("a", "c")}})
                self.assertEqual(len(self.store.playlists()) - before, count)

    def test_the_two_links_of_a_youtube_album_are_one_playlist(self):
        album, listed = "https://music.youtube.com/browse/MPREb_a", "https://music.youtube.com/playlist?list=OLAK5uy_b"
        pages = {album: {"tracks": songs("a", "b"), "sameAs": listed}, listed: {"tracks": songs("a2", "b"), "sameAs": album}}
        for first, then, ids in ((album, listed, ["a", "b"]), (listed, album, ["a2", "b"])):
            with self.subTest(first):
                self.paste_pages(first, then, pages)
                self.assertEqual(self.ids(), [ids])
                self.library.deletePlaylist(self.created[-1])

    def test_the_playlist_of_the_very_same_link_goes_first(self):
        """Both countries' links could be imported before they were known to be one playlist."""
        us, dk = (f"https://music.apple.com/{c}/playlist/mine/pl.u-abc" for c in ("us", "dk"))
        old = self.store.create_playlist("Old", songs("a"), source=us)
        self.store.create_playlist("New", songs("a"), source=dk)
        self.paste_pages(us, us, {us: {"tracks": songs("a", "b")}})
        self.assertEqual(self.created, [old, old])

    def test_another_link_adds_nothing_when_the_playlists_own_cannot_be_read(self):
        us, dk = (f"https://music.apple.com/{c}/playlist/mine/pl.u-abc" for c in ("us", "dk"))
        pages = {us: {"tracks": songs("a")}, dk: {"tracks": songs("a", "b-dk")}}
        self.paste_pages(us, us, pages)
        self.paste_pages(dk, dk, {**pages, us: lib.imports.ImportFailed("down")})
        self.assertEqual(self.ids(), [["a"]])
        self.assertEqual(self.toasts[-1], "down")

    def match_result(self, score):
        """The messages of pasting a link with a new song, with the real matching."""
        self.paste(songs("a"))
        self.library.resolver = mock.Mock(match=mock.Mock(return_value={"s": score}))
        self.toasts.clear()
        info = {"name": "From Spotify", "source": SOURCE, "tracks": songs("a", "b")}
        with mock.patch.object(spotify_import, "fetch", return_value=info), \
             mock.patch.object(self.library, "_patch_from", return_value={"matchScore": score}):
            self.library.importLink(SOURCE)
        self.library.resolver.match.assert_called_once()
        return self.toasts[1:]  # after "Reading…"

    def test_matching_does_not_hide_how_many_songs_were_added(self):
        added = trn("{n} new song added to “{name}”", "{n} new songs added to “{name}”", 1, name="From Spotify")
        self.assertEqual(self.match_result(100), [added])

    def test_a_new_song_matched_unsurely_is_still_said(self):
        messages = self.match_result(1)
        self.assertEqual(len(messages), 2)
        self.assertIn("?", messages[1])

    def test_move_and_dedupe_via_library_slots(self):
        pid = self.store.create_playlist("List", [
            make_track("yt:track:1", "One", "A"),
            make_track("yt:track:2", "Two", "B"),
            make_track("yt:track:2", "Two", "B"),
        ])
        self.library.moveInPlaylist(pid, 0, 2)
        self.assertEqual(self.store.playlist(pid)["tracks"][2]["uri"], "yt:track:1")
        self.library.dedupePlaylist(pid)
        self.assertEqual([t["uri"] for t in self.store.playlist(pid)["tracks"]], ["yt:track:2", "yt:track:1"])
        self.assertTrue(any("duplicate" in t.lower() or "duplikat" in t.lower() for t in self.toasts))


@unittest.skipIf(lib is None, "PySide6 is not installed")
class LocalFilesGroupingTests(unittest.TestCase):
    def test_tag_int_and_sort_key_numeric_disc_and_track(self):
        tags = {"tracknumber": ["2/12"], "discnumber": ["01/02"]}
        self.assertEqual(localfiles._tag_int(tags, "tracknumber"), 2)
        self.assertEqual(localfiles._tag_int(tags, "discnumber"), 1)
        self.assertEqual(localfiles._tag_int({"tracknumber": ["bad"]}, "tracknumber"), 0)

        t10 = make_track("local:file:10", "Zed", "Same", "Album", discNo=1, trackNo=10)
        t2 = make_track("local:file:2", "Alpha", "Same", "Album", discNo=1, trackNo=2)
        d2 = make_track("local:file:3", "Encore", "Same", "Album", discNo=2, trackNo=1)
        ordered = sorted([t10, d2, t2], key=localfiles.sort_key)
        self.assertEqual([t["trackNo"] for t in ordered], [2, 10, 1])
        self.assertEqual([t["discNo"] for t in ordered], [1, 1, 2])

    def test_local_files_groups_albums_artists_and_folders(self):
        tmp = Path(tempfile.mkdtemp())
        album_a = tmp / "ArtistOne" / "FirstRecord"
        album_b = tmp / "ArtistTwo" / "SecondRecord"
        album_a.mkdir(parents=True)
        album_b.mkdir(parents=True)
        f1 = album_a / "02.mp3"
        f2 = album_a / "01.mp3"
        f3 = album_b / "01.mp3"
        for f in (f1, f2, f3):
            f.write_bytes(b"")

        p1, p2, p3 = localfiles.PREFIX + str(f1), localfiles.PREFIX + str(f2), localfiles.PREFIX + str(f3)
        with mock.patch.object(localfiles, "INDEX_FILE", tmp / "idx.json"):
            lf = localfiles.LocalFiles({"local_folders": []})
            lf._index = {
                str(f1): {"track": make_track(p1, "Second", "ArtistOne", "FirstRecord", discNo=1, trackNo=2)},
                str(f2): {"track": make_track(p2, "First", "ArtistOne", "FirstRecord", discNo=1, trackNo=1, imageSmall="img1")},
                str(f3): {"track": make_track(p3, "Solo", "ArtistTwo", "SecondRecord", discNo=1, trackNo=1)},
            }

            albums = lf.groups("albums")
            self.assertEqual([g["name"] for g in albums], ["FirstRecord", "SecondRecord"])
            self.assertEqual(albums[0]["imageSmall"], "img1")
            self.assertEqual([t["name"] for t in albums[0]["tracks"]], ["First", "Second"])

            artists = lf.groups("artists")
            self.assertEqual([g["name"] for g in artists], ["ArtistOne", "ArtistTwo"])
            self.assertEqual(artists[0]["count"], 2)

            folders = lf.groups("folders")
            self.assertEqual([g["name"] for g in folders], ["FirstRecord", "SecondRecord"])
            self.assertEqual(lf.groups("unknown"), [])
