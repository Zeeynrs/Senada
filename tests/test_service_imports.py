"""Importing public playlists, albums and songs from Deezer, Apple Music, TIDAL and SoundCloud
(senada/imports.py and its importers), offline: the services' answers are canned."""

import json
import unittest
from unittest import mock

try:
    from senada import import_apple, import_common, import_deezer, import_soundcloud, import_tidal, imports, spotify_import
except ImportError:  # PySide6 not installed
    imports = None


def track_shape(test, t, scheme):
    test.assertTrue(t["uri"].startswith(f"{scheme}:track:"), t["uri"])
    for key in ("id", "name", "artists", "album", "imageSmall", "image", "imageLarge", "durationMs", "explicit", "playable"):
        test.assertIn(key, t)


@unittest.skipIf(imports is None, "PySide6 is not installed")
class Links(unittest.TestCase):
    def check(self, link, service, kind, sid):
        found = imports.parse(link)
        self.assertIsNotNone(found, link)
        module, k, i = found
        self.assertEqual((module.NAME, k, i), (service, kind, sid))

    def test_deezer(self):
        self.check("https://www.deezer.com/en/playlist/3155776842", "Deezer", "playlist", "3155776842")
        self.check("https://www.deezer.com/album/302127?utm_source=x", "Deezer", "album", "302127")
        self.check("deezer.com/pt-br/track/3135556", "Deezer", "track", "3135556")

    def test_apple_music(self):
        self.check("https://music.apple.com/us/playlist/todays-hits/pl.f4d106fed2bd41149aaacabb233eb5eb",
                   "Apple Music", "playlist", "us_pl.f4d106fed2bd41149aaacabb233eb5eb")
        self.check("https://music.apple.com/id/album/1989-taylors-version/1708308989", "Apple Music", "album", "id_1708308989")
        # a song shared from its album
        self.check("https://music.apple.com/gb/album/style/1440935467?i=1440935808", "Apple Music", "track", "gb_1440935808")
        self.check("https://music.apple.com/us/song/style/1440935808", "Apple Music", "track", "us_1440935808")
        self.check("https://music.apple.com/us/playlist/my-mix/pl.u-AkAmPlyUxXXXX", "Apple Music", "playlist", "us_pl.u-AkAmPlyUxXXXX")

    def test_tidal(self):
        self.check("https://tidal.com/browse/playlist/36ea71a8-445e-41a4-82ab-6628c581535d", "TIDAL", "playlist",
                   "36ea71a8-445e-41a4-82ab-6628c581535d")
        self.check("https://listen.tidal.com/album/77640617", "TIDAL", "album", "77640617")
        self.check("https://tidal.com/track/77640618/u", "TIDAL", "track", "77640618")

    def test_soundcloud(self):
        self.check("https://soundcloud.com/forss/sets/soulhack", "SoundCloud", "playlist", "forss/sets/soulhack")
        self.check("https://soundcloud.com/forss/city-ports?in=forss/sets/soulhack", "SoundCloud", "track", "forss/city-ports")
        self.assertIsNone(imports.parse("https://soundcloud.com/forss/likes"))
        self.assertIsNone(imports.parse("https://soundcloud.com/discover/sets"))

    def test_spotify_still_works(self):
        self.check("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M", "Spotify", "playlist", "37i9dQZF1DXcBWIGoYBM5M")

    def test_older_and_shorter_apple_links(self):
        self.check("https://itunes.apple.com/us/album/1989/id1440935467?i=1440935808", "Apple Music", "track", "us_1440935808")
        self.check("https://itunes.apple.com/gb/album/discovery/id697194953", "Apple Music", "album", "gb_697194953")
        self.check("https://music.apple.com/album/discovery/697194953", "Apple Music", "album", "us_697194953")

    def test_soundcloud_private_links_keep_their_secret(self):
        self.check("https://soundcloud.com/a/sets/b/s-AbC123", "SoundCloud", "playlist", "a/sets/b/s-AbC123")
        self.check("https://soundcloud.com/a/b/s-AbC123?si=x", "SoundCloud", "track", "a/b/s-AbC123")

    def test_a_link_is_only_a_link_at_the_start(self):
        self.assertTrue(imports.is_link("https://soundcloud.com/forss"))
        self.assertTrue(imports.is_link("  deezer.com/playlist/1"))
        self.assertFalse(imports.is_link("deezer.com best playlists"))
        self.assertFalse(imports.is_link("lagu deezer.com/playlist/1"))

    def test_other_links_are_not_imports(self):
        for link in ("https://music.youtube.com/playlist?list=PLx", "https://example.com/playlist/1", "hello"):
            self.assertIsNone(imports.parse(link))
            self.assertIsNone(imports.service_for(link))

    def test_short_links_are_followed(self):
        with mock.patch.object(import_common, "final_url", return_value="https://www.deezer.com/en/album/302127") as follow, \
                mock.patch.object(import_deezer, "fetch", return_value={"tracks": []}) as fetch:
            kind, _ = imports.read("https://link.deezer.com/s/30ABCdef")
        follow.assert_called_once()
        fetch.assert_called_once_with("album", "302127")
        self.assertEqual(kind, "album")

    def test_unknown_link_says_so(self):
        with self.assertRaises(import_common.ImportFailed):
            imports.read("https://soundcloud.com/forss/likes")


@unittest.skipIf(imports is None, "PySide6 is not installed")
class Uris(unittest.TestCase):
    def test_imported_tracks_and_collections(self):
        for uri in ("spotify:track:x", "deezer:track:1", "apple:track:1", "tidal:track:1", "soundcloud:track:1"):
            self.assertTrue(imports.is_imported(uri), uri)
        for uri in ("yt:track:x", "local:file:/a.mp3", "", "deezer:album:1"):
            self.assertFalse(imports.is_imported(uri), uri)
        self.assertEqual(imports.from_collection_id("dz-302127")[1], "302127")
        self.assertEqual(imports.from_collection_id("am-us_pl.abc")[0].NAME, "Apple Music")
        self.assertIsNone(imports.from_collection_id("PLabc"))

    def test_a_song_link_kept_with_the_song_wins(self):
        from senada import links
        track = {"uri": "soundcloud:track:101", "url": "https://soundcloud.com/forss/city-ports"}
        self.assertEqual(links.track_link(track), "https://soundcloud.com/forss/city-ports")
        self.assertEqual(links.track_link({"uri": "deezer:track:1"}), "https://www.deezer.com/track/1")
        self.assertEqual(links.track_link({"uri": "local:file:/a.mp3"}), "")

    def test_odd_answers_are_reported_as_unreadable(self):
        # a service answering in a shape it never did: a message, not a crash
        with mock.patch.object(import_deezer, "fetch", side_effect=AttributeError("'str' object has no attribute 'get'")):
            with self.assertRaises(import_common.ImportFailed):
                imports.read("https://www.deezer.com/playlist/1")
        with mock.patch.object(import_common, "get_json", return_value={"error": "boom"}):
            with self.assertRaises(import_common.ImportFailed):
                imports.read("https://www.deezer.com/playlist/1")

    def test_links_to_the_song(self):
        self.assertEqual(imports.track_link("deezer:track:3135556"), "https://www.deezer.com/track/3135556")
        self.assertEqual(imports.track_link("tidal:track:77640618"), "https://tidal.com/browse/track/77640618")
        self.assertEqual(imports.track_link("apple:track:1440935808"), "https://music.apple.com/song/1440935808")
        self.assertEqual(imports.track_link("spotify:track:abc"), "https://open.spotify.com/track/abc")
        self.assertEqual(imports.track_link("yt:track:abc"), "")
        self.assertEqual(imports.service_name("deezer:track:1"), "Deezer")


DEEZER_TRACK = {"id": 1, "type": "track", "title": "One More Time", "duration": 320, "explicit_lyrics": False,
                "readable": True, "artist": {"name": "Daft Punk"},
                "album": {"title": "Discovery", "cover_medium": "m.jpg", "cover_big": "b.jpg", "cover_xl": "xl.jpg"}}


@unittest.skipIf(imports is None, "PySide6 is not installed")
class Deezer(unittest.TestCase):
    def test_playlist_is_read_page_by_page(self):
        answers = {
            "https://api.deezer.com/playlist/9": {
                "title": "Mix", "description": "d", "nb_tracks": 3, "creator": {"name": "Ann"},
                "picture_medium": "pm", "picture_big": "pb", "picture_xl": "px",
                "tracks": {"data": [DEEZER_TRACK, {**DEEZER_TRACK, "id": 2}], "next": "https://api.deezer.com/playlist/9/tracks?index=2"}},
            "https://api.deezer.com/playlist/9/tracks?index=2": {"data": [{**DEEZER_TRACK, "id": 3}]},
        }
        with mock.patch.object(import_common, "get_json", side_effect=lambda url, *a, **k: answers[url]):
            page = import_deezer.fetch("playlist", "9")
        self.assertEqual([t["uri"] for t in page["tracks"]], ["deezer:track:1", "deezer:track:2", "deezer:track:3"])
        t = page["tracks"][0]
        track_shape(self, t, "deezer")
        self.assertEqual((t["name"], t["artists"], t["album"], t["durationMs"], t["image"]),
                         ("One More Time", "Daft Punk", "Discovery", 320000, "b.jpg"))
        self.assertEqual((page["id"], page["uri"], page["name"], page["subtitle"], page["image"]),
                         ("dz-9", "senada:playlist:dz-9", "Mix", "Ann", "pb"))

    def test_a_long_playlist_is_read_to_its_end(self):
        # the playlist itself lists only its first songs and no next page
        first = [{**DEEZER_TRACK, "id": i} for i in range(1, 401)]
        rest = [{**DEEZER_TRACK, "id": i} for i in range(401, 451)]

        def get_json(url, *a, **k):
            if url == "https://api.deezer.com/playlist/9":
                return {"title": "Long", "nb_tracks": 450, "tracks": {"data": first}}
            self.assertIn("/playlist/9/tracks?", url)
            self.assertIn("index=400", url)
            return {"data": rest}
        with mock.patch.object(import_common, "get_json", side_effect=get_json):
            page = import_deezer.fetch("playlist", "9")
        self.assertEqual(len(page["tracks"]), 450)

    def test_a_read_that_stops_early_says_so(self):
        def get_json(url, *a, **k):
            return {"data": []} if "/tracks?" in url else {"title": "Cut", "nb_tracks": 5, "tracks": {"data": [DEEZER_TRACK]}}
        with mock.patch.object(import_common, "get_json", side_effect=get_json):
            self.assertFalse(import_deezer.fetch("playlist", "9")["complete"])

    def test_missing_or_private(self):
        with mock.patch.object(import_common, "get_json", return_value={"error": {"code": 800, "message": "no data"}}):
            with self.assertRaises(import_common.ImportFailed):
                import_deezer.fetch("playlist", "1")


APPLE_LOOKUP = {"resultCount": 3, "results": [
    {"wrapperType": "collection", "collectionName": "1989", "artistName": "Taylor Swift",
     "artworkUrl100": "https://is1.mzstatic.com/a/100x100bb.jpg", "collectionViewUrl": "https://music.apple.com/us/album/1989/1"},
    {"wrapperType": "track", "kind": "song", "trackId": 11, "trackName": "Style", "artistName": "Taylor Swift",
     "collectionName": "1989", "trackTimeMillis": 231000, "trackExplicitness": "notExplicit",
     "artworkUrl100": "https://is1.mzstatic.com/a/100x100bb.jpg"},
    {"wrapperType": "track", "kind": "song", "trackId": 12, "trackName": "Clean", "artistName": "Taylor Swift",
     "collectionName": "1989", "trackTimeMillis": 271000, "trackExplicitness": "explicit",
     "artworkUrl100": "https://is1.mzstatic.com/a/100x100bb.jpg"},
]}


def apple_song(i, title):
    return {"id": str(i), "title": title, "artistName": "Artist", "duration": 200000, "showExplicitBadge": False,
            "contentDescriptor": {"kind": "song", "identifiers": {"storeAdamID": str(i)}},
            "tertiaryLinks": [{"title": "Album"}],
            "artwork": {"dictionary": {"url": "https://img/{w}x{h}{c}.{f}"}}}


def apple_page(songs, total):
    data = {"data": [{"data": {"sections": [
        {"items": [{"title": "Today's Hits", "subtitleLinks": [{"title": "Apple Music Hits"}],
                    "contentDescriptor": {"kind": "playlist"},
                    "artwork": {"dictionary": {"url": "https://img/pl/{w}x{h}bb.{f}"}}}]},
        {"items": songs},
        {"items": [{"title": "More", "contentDescriptor": {"kind": "playlist"}}]},
    ]}}]}
    return ('<html><head><meta property="og:description" content="Playlist · %d Songs"></head><body>'
            '<script type="application/json" id="serialized-server-data">%s</script></body></html>') % (total, json.dumps(data))


@unittest.skipIf(imports is None, "PySide6 is not installed")
class AppleMusic(unittest.TestCase):
    def test_album_from_the_itunes_lookup(self):
        with mock.patch.object(import_common, "get_json", return_value=APPLE_LOOKUP) as get:
            page = import_apple.fetch("album", "us_1")
        self.assertIn("id=1", get.call_args[0][0])
        self.assertEqual([t["name"] for t in page["tracks"]], ["Style", "Clean"])
        t = page["tracks"][1]
        track_shape(self, t, "apple")
        self.assertEqual((t["uri"], t["album"], t["durationMs"], t["explicit"]), ("apple:track:12", "1989", 271000, True))
        self.assertEqual(t["imageLarge"], "https://is1.mzstatic.com/a/1200x1200bb.jpg")
        self.assertEqual((page["kind"], page["name"], page["subtitle"]), ("album", "1989", "Taylor Swift"))

    def test_playlist_from_its_page(self):
        songs = [apple_song(1, "One"), apple_song(2, "Two"), apple_song(1, "One")]   # the same song twice: once
        with mock.patch.object(import_common, "get_text", return_value=apple_page(songs, 2)):
            page = import_apple.fetch("playlist", "us_pl.abc")
        self.assertEqual([t["uri"] for t in page["tracks"]], ["apple:track:1", "apple:track:2"])
        self.assertEqual(page["tracks"][0]["image"], "https://img/600x600bb.jpg")
        self.assertEqual((page["name"], page["subtitle"], page["image"]), ("Today's Hits", "Apple Music Hits", "https://img/pl/600x600bb.jpg"))
        self.assertNotIn("first", page["note"])
        self.assertTrue(page["complete"])

    def test_the_count_is_the_songs_not_a_number_in_the_name(self):
        html = apple_page([apple_song(1, "One")], 1).replace("Playlist · 1 Songs", "Top 100 Hits · Playlist · 1 Songs")
        with mock.patch.object(import_common, "get_text", return_value=html):
            page = import_apple.fetch("playlist", "us_pl.abc")
        self.assertNotIn("first", page["note"])

    def test_a_long_playlist_says_only_the_first_songs_are_read(self):
        with mock.patch.object(import_common, "get_text", return_value=apple_page([apple_song(1, "One")], 250)):
            page = import_apple.fetch("playlist", "us_pl.abc")
        self.assertIn("first 1", page["note"])
        self.assertFalse(page["complete"])


TIDAL_EMBED = """<html><script>
    window.tidalCountryCode='ID';
    window.tidalMediaSessionMetadata={"5":{"album":"Midnight Sun","artist":"Zara Larsson","title":"Midnight Sun","artwork":[{"sizes":"160x160","src":"s160.jpg"},{"sizes":"320x320","src":"s320.jpg"},{"sizes":"640x640","src":"s640.jpg"}]},"6":{"album":"Folded","artist":"Kehlani","title":"Folded","artwork":[]}};
</script></html>"""


@unittest.skipIf(imports is None, "PySide6 is not installed")
class Tidal(unittest.TestCase):
    def test_playlist_from_the_embed_player(self):
        def get_text(url, *a, **k):
            return TIDAL_EMBED if "embed.tidal.com/playlists/" in url else "<html><title>Pop Hits</title></html>"
        with mock.patch.object(import_common, "get_text", side_effect=get_text):
            page = import_tidal.fetch("playlist", "36ea71a8-445e-41a4-82ab-6628c581535d")
        self.assertEqual([t["uri"] for t in page["tracks"]], ["tidal:track:5", "tidal:track:6"])
        t = page["tracks"][0]
        track_shape(self, t, "tidal")
        self.assertEqual((t["name"], t["artists"], t["album"], t["imageSmall"], t["image"], t["imageLarge"]),
                         ("Midnight Sun", "Zara Larsson", "Midnight Sun", "s160.jpg", "s320.jpg", "s640.jpg"))
        self.assertEqual((page["name"], page["image"]), ("Pop Hits", "s320.jpg"))

    def test_album_name_without_the_page_title_around_it(self):
        def get_text(url, *a, **k):
            return TIDAL_EMBED if "embed.tidal.com" in url else "<html><title>Achtung Baby by U2 on TIDAL</title></html>"
        with mock.patch.object(import_common, "get_text", side_effect=get_text):
            page = import_tidal.fetch("album", "77640617")
        self.assertEqual((page["kind"], page["name"]), ("album", "Achtung Baby"))

    def test_embed_data_followed_by_more_script_on_the_same_line(self):
        embed = TIDAL_EMBED.replace("}};\n", "}};window.other=1;\n")
        self.assertIn("window.other=1", embed)
        with mock.patch.object(import_common, "get_text", side_effect=lambda url, *a, **k: embed if "embed" in url else ""):
            page = import_tidal.fetch("playlist", "36ea71a8-445e-41a4-82ab-6628c581535d")
        self.assertEqual(len(page["tracks"]), 2)

    def test_no_songs_is_not_found(self):
        with mock.patch.object(import_common, "get_text", return_value="<html>nothing</html>"):
            with self.assertRaises(import_common.ImportFailed):
                import_tidal.fetch("playlist", "36ea71a8-445e-41a4-82ab-6628c581535d")


SC_TRACK = {"id": 101, "kind": "track", "title": "City Ports", "duration": 142233,
            "artwork_url": "https://i1.sndcdn.com/artworks-1-large.jpg", "user": {"username": "Forss"},
            "publisher_metadata": {"artist": "Forss"}}


@unittest.skipIf(imports is None, "PySide6 is not installed")
class SoundCloud(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(import_soundcloud, "_client_id", return_value="cid")
        p.start()
        self.addCleanup(p.stop)

    def test_set_fills_in_the_songs_it_only_lists(self):
        playlist = {"kind": "playlist", "id": 18, "title": "Soulhack", "set_type": "album", "user": {"username": "Forss"},
                    "permalink_url": "https://soundcloud.com/forss/sets/soulhack", "artwork_url": None,
                    "tracks": [SC_TRACK, {"id": 102, "kind": "track"}]}
        more = [{**SC_TRACK, "id": 102, "title": "Flow - Remix", "publisher_metadata": None, "user": {"username": "uploader"}}]

        def get_json(url, *a, **k):
            if "/resolve?" in url:
                return playlist
            if "/tracks?" in url:
                self.assertIn("ids=102", url)
                return more
            raise AssertionError(url)
        with mock.patch.object(import_common, "get_json", side_effect=get_json):
            page = import_soundcloud.fetch("playlist", "forss/sets/soulhack")
        self.assertEqual([t["uri"] for t in page["tracks"]], ["soundcloud:track:101", "soundcloud:track:102"])
        first, second = page["tracks"]
        track_shape(self, first, "soundcloud")
        self.assertEqual((first["name"], first["artists"], first["durationMs"]), ("City Ports", "Forss", 142233))
        self.assertEqual(first["imageLarge"], "https://i1.sndcdn.com/artworks-1-t500x500.jpg")
        # "Artist - Title" uploads without the artist set apart
        self.assertEqual((second["name"], second["artists"]), ("Remix", "Flow"))
        self.assertEqual((page["id"], page["kind"], page["name"]), ("sc-18", "album", "Soulhack"))
        self.assertEqual(page["image"], first["image"])   # no artwork of its own: the first song's

    def test_songs_keep_their_address(self):
        with mock.patch.object(import_common, "get_json",
                               return_value={**SC_TRACK, "permalink_url": "https://soundcloud.com/forss/city-ports"}):
            page = import_soundcloud.fetch("track", "forss/city-ports")
        self.assertEqual(page["tracks"][0]["url"], "https://soundcloud.com/forss/city-ports")

    def test_opened_again_by_its_id(self):
        with mock.patch.object(import_common, "get_json", return_value={"kind": "playlist", "id": 18, "title": "S",
                                                                         "tracks": [SC_TRACK]}) as get:
            import_soundcloud.fetch("playlist", "18")
        self.assertIn("/playlists/18?", get.call_args[0][0])

    def test_a_stale_client_id_is_replaced_once(self):
        calls = []

        def get_json(url, *a, **k):
            calls.append(url)
            if len(calls) == 1:
                raise import_common.ImportFailed("refused", code=401)
            return {"kind": "track", **SC_TRACK}
        with mock.patch.object(import_common, "get_json", side_effect=get_json), \
                mock.patch.object(import_soundcloud, "_client_id", side_effect=["old", "new"]) as cid:
            page = import_soundcloud.fetch("track", "forss/city-ports")
        self.assertEqual(len(calls), 2)
        self.assertEqual(cid.call_args_list[1], mock.call(refresh=True))
        self.assertEqual(page["tracks"][0]["uri"], "soundcloud:track:101")


@unittest.skipIf(imports is None, "PySide6 is not installed")
class Spotify(unittest.TestCase):
    def test_a_page_says_whether_the_whole_playlist_was_read(self):
        song = {"uri": "spotify:track:a", "title": "A"}
        for complete in (True, False):
            with mock.patch.object(spotify_import, "_entity", return_value=({"name": "Mix", "trackList": [song]}, "")), \
                    mock.patch.object(spotify_import, "_full_playlist",
                                      side_effect=lambda sid, token, first: ({}, first, complete)):
                page = spotify_import.fetch("playlist", "9")
            self.assertIs(page["complete"], complete)

    def test_a_playlist_that_stops_early_says_so(self):
        def answer(ids, total):
            items = [{"itemV2": {"data": {"__typename": "Track", "uri": f"spotify:track:{i}", "name": i}}} for i in ids]
            return {"data": {"playlistV2": {"content": {"items": items, "totalCount": total}}}}
        for second, ids, complete in ((["c"], ["a", "b", "c"], True), ([], ["a", "b"], False)):
            with mock.patch.object(spotify_import, "_request_json", side_effect=[answer(["a", "b"], 3), answer(second, 3)]):
                _, tracks, whole = spotify_import._full_playlist("9", "token", [])
            self.assertEqual(([t["id"] for t in tracks], whole), (ids, complete))


if __name__ == "__main__":
    unittest.main()
