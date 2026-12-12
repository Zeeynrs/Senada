"""Which links import what, offline (run: python -m unittest discover tests)."""

import unittest
from unittest import mock

from senada import library, ytmusic
from senada.library import ImportLinkError, _yt_link, youtube_collection


class Links(unittest.TestCase):
    def test_youtube_music_links(self):
        self.assertEqual(_yt_link("https://music.youtube.com/playlist?list=PLabc&si=x"), ("playlist", "PLabc"))
        self.assertEqual(_yt_link("https://www.youtube.com/playlist?list=PLabc"), ("playlist", "PLabc"))
        self.assertEqual(_yt_link("music.youtube.com/browse/MPREb_abc"), ("album", "MPREb_abc"))

    def test_song_played_from_a_playlist_imports_the_playlist(self):
        link = "https://music.youtube.com/watch?v=abc&list=PLxyz"
        self.assertEqual(_yt_link(link), ("track", "abc"))  # search: the song
        self.assertEqual(_yt_link(link, list_first=True), ("playlist", "PLxyz"))  # import: the playlist


class Collection(unittest.TestCase):
    def test_account_lists_and_mixes_are_explained(self):
        with mock.patch.object(ytmusic, "playlist") as fetch:
            for cid in ("LM", "WL", "RDAMVMabc"):
                with self.assertRaises(ImportLinkError):
                    youtube_collection("playlist", cid)
            fetch.assert_not_called()

    def test_editorial_playlist_imports_with_its_link(self):
        page = {"name": "Lofi", "tracks": [{"uri": "yt:track:a"}]}
        with mock.patch.object(ytmusic, "playlist", return_value=page) as fetch:
            got = youtube_collection("playlist", "RDCLAK5uy_abc")
        fetch.assert_called_once_with("RDCLAK5uy_abc", limit=library.YT_IMPORT_LIMIT)
        self.assertEqual(got["source"], "https://music.youtube.com/playlist?list=RDCLAK5uy_abc")

    def test_private_or_missing_playlist(self):
        with mock.patch.object(ytmusic, "playlist", return_value={"name": "Playlist", "tracks": []}):
            with self.assertRaises(ImportLinkError):
                youtube_collection("playlist", "PLprivate")
        with mock.patch.object(ytmusic, "playlist", side_effect=ytmusic.YTMusicError("refused (HTTP 404)")):
            with self.assertRaises(ImportLinkError):
                youtube_collection("playlist", "PLgone")

    def test_a_playlist_cut_off_by_an_error_says_so(self):
        first = {"contents": {"twoColumnBrowseResultsRenderer": {"secondaryContents": {"sectionListRenderer": {"contents": [
            {"musicPlaylistShelfRenderer": {"contents": [{"row": "a"}, {"continuationItemRenderer": {
                "continuationEndpoint": {"continuationCommand": {"token": "next"}}}}]}}]}}}}}
        rest = {"onResponseReceivedActions": [{"appendContinuationItemsAction": {"continuationItems": [{"row": "b"}]}}]}
        song = {"imageSmall": "s", "image": "i", "imageLarge": "l"}

        def split(items, context=None):
            return [{**song, "id": i["row"], "uri": "yt:track:" + i["row"]} for i in items if "row" in i], []
        for second, ids, complete in ((rest, ["a", "b"], True), (ytmusic.YTMusicError("down"), ["a"], False)):
            with mock.patch.object(ytmusic, "_post", side_effect=[first, second]), \
                    mock.patch.object(ytmusic, "_split", side_effect=split):
                page = youtube_collection("playlist", "PLabc")
            self.assertEqual([t["id"] for t in page["tracks"]], ids)
            self.assertIs(page["complete"], complete)

    def test_an_album_names_its_other_link(self):
        """An album has two links (its page, and a playlist of its songs): each names the other."""
        album, songs = "https://music.youtube.com/browse/MPREb_a", "https://music.youtube.com/playlist?list=OLAK5uy_b"
        resp = {"microformat": {"microformatDataRenderer": {"urlCanonical": songs}}}
        with mock.patch.object(ytmusic, "_post", return_value=resp):
            self.assertEqual(ytmusic.album("MPREb_a")["sameAs"], songs)
        for ids, other in ((["MPREb_a", ""], album), (["MPREb_a", "MPREb_c"], ""), ([""], "")):
            page = {"name": "Playlist", "tracks": [{"uri": f"yt:track:{n}", "albumId": i} for n, i in enumerate(ids)]}
            with mock.patch.object(ytmusic, "playlist", return_value=page):
                self.assertEqual(youtube_collection("playlist", "OLAK5uy_b").get("sameAs", ""), other)
        with mock.patch.object(ytmusic, "playlist", return_value={"tracks": [{"uri": "yt:track:1", "albumId": "MPREb_a"}]}):
            self.assertNotIn("sameAs", youtube_collection("playlist", "PLmine"))   # a playlist, not the album

    def test_the_songs_of_an_album_are_named_after_it(self):
        """YouTube Music gives no title for an album's list of songs (list=OLAK5uy_…)."""
        song = {"id": "a", "imageSmall": "s", "image": "i", "imageLarge": "l"}
        for albums, title, name in ((["25", "25", ""], "", "25"), (["25", "21"], "", "Playlist"), ([], "", "Playlist"),
                                    (["25"], "My mix", "My mix")):
            tracks = [{**song, "album": album} for album in albums]
            with mock.patch.object(ytmusic, "_post", return_value={}), \
                    mock.patch.object(ytmusic, "_responsive_header", return_value={"title": {"runs": [{"text": title}]}}), \
                    mock.patch.object(ytmusic, "_playlist_tracks", return_value=(tracks, True)):
                self.assertEqual(ytmusic.playlist("OLAK5uy_b")["name"], name)


if __name__ == "__main__":
    unittest.main()
