"""Music videos behind the Desktop full view (senada/videos.py): the official video of the song
is found by a search and played from a video-only stream; songs without one keep the cover.
Run: python -m unittest discover tests"""

import unittest

from senada import videos
from tests.test_recovery import SyncWorker


def candidate(vid, name, artists, ms, kind="MUSIC_VIDEO_TYPE_OMV"):
    return {"id": vid, "uri": f"yt:track:{vid}", "name": name, "artists": artists, "durationMs": ms, "videoType": kind}


SONG = {"uri": "yt:track:song1", "id": "song1", "name": "Blinding Lights", "artists": "The Weeknd",
        "durationMs": 200000, "videoType": "MUSIC_VIDEO_TYPE_ATV"}


class Pick(unittest.TestCase):
    def test_prefers_the_official_video_of_the_same_artist(self):
        found = [
            candidate("fan1", "Blinding Lights by The Weeknd", "ButenkoDV", 205000, "MUSIC_VIDEO_TYPE_UGC"),
            candidate("omv1", "Blinding Lights (Official Video)", "The Weeknd", 263000),
        ]
        self.assertEqual(videos.pick(SONG, found), "omv1")

    def test_of_two_official_videos_takes_the_one_as_long_as_the_song(self):
        found = [
            candidate("long", "Blinding Lights (Official Video)", "The Weeknd", 263000),
            candidate("same", "Blinding Lights", "The Weeknd", 201000),
        ]
        self.assertEqual(videos.pick(SONG, found), "same")

    def test_lyric_videos_live_versions_and_covers_are_not_music_videos(self):
        found = [
            candidate("lyr", "The Weeknd - Blinding Lights (Lyrics)", "7clouds", 200000, "MUSIC_VIDEO_TYPE_UGC"),
            candidate("live", "Blinding Lights (Live at the Grammys)", "The Weeknd", 210000),
            candidate("cov", "Blinding Lights (Cover)", "Someone Else", 199000),
        ]
        self.assertEqual(videos.pick(SONG, found), "")

    def test_another_song_by_the_artist_is_not_taken(self):
        found = [candidate("star", "Starboy (Official Video)", "The Weeknd", 230000)]
        self.assertEqual(videos.pick(SONG, found), "")

    def test_an_upload_by_the_artist_counts_when_there_is_no_official_one(self):
        found = [candidate("up", "Blinding Lights (Music Video)", "The Weeknd", 200000, "MUSIC_VIDEO_TYPE_UGC")]
        self.assertEqual(videos.pick(SONG, found), "up")

    def test_nothing_found(self):
        self.assertEqual(videos.pick(SONG, []), "")


class FakeStreams:
    def __init__(self):
        self.asked = []

    def resolve(self, video_id):
        self.asked.append(video_id)
        return f"https://video/{video_id}"

    def cached(self, video_id):
        return None


class Lookup(unittest.TestCase):
    def setUp(self):
        self.searches = []
        self.results = [candidate("omv1", "Blinding Lights", "The Weeknd", 200000)]

        def search(query, videos=False):
            self.searches.append((query, videos))
            return list(self.results)

        self.streams = FakeStreams()
        self.mv = videos.MusicVideos(SyncWorker(), streams=self.streams, search=search, cache_file=None)
        self.got = []
        self.mv.found.connect(lambda uri, url: self.got.append((uri, url)))

    def test_finds_the_video_and_its_stream(self):
        self.mv.request(SONG)
        self.assertEqual(self.searches, [("the weeknd blinding lights", True)])
        self.assertEqual(self.got, [("yt:track:song1", "https://video/omv1")])

    def test_the_video_of_a_song_is_looked_up_once(self):
        self.mv.request(SONG)
        self.mv.request(SONG)
        self.assertEqual(len(self.searches), 1)
        self.assertEqual(self.streams.asked, ["omv1", "omv1"])  # the address itself may expire

    def test_a_music_video_that_plays_is_its_own_video(self):
        self.mv.request({**SONG, "uri": "yt:track:omv9", "id": "omv9", "videoType": "MUSIC_VIDEO_TYPE_OMV"})
        self.assertEqual(self.searches, [])
        self.assertEqual(self.got, [("yt:track:omv9", "https://video/omv9")])

    def test_a_song_without_a_video_says_so(self):
        self.results = []
        self.mv.request(SONG)
        self.assertEqual(self.got, [("yt:track:song1", "")])
        self.assertEqual(self.streams.asked, [])

    def test_a_music_file_of_your_own_is_looked_up_by_its_tags(self):
        song = {**SONG, "uri": "local:file:C:/music/blinding.mp3", "videoType": ""}
        self.mv.request(song)
        self.assertEqual(self.searches, [("the weeknd blinding lights", True)])
        self.assertEqual(self.got, [("local:file:C:/music/blinding.mp3", "https://video/omv1")])

    def test_a_song_without_an_artist_is_not_looked_up(self):
        self.mv.request({"uri": "local:file:C:/music/track01.mp3", "name": "Track 01", "artists": ""})
        self.assertEqual(self.searches, [])
        self.assertEqual(self.got, [("local:file:C:/music/track01.mp3", "")])

    def test_a_failed_lookup_falls_back_to_the_cover(self):
        def broken(query, videos=False):
            raise OSError("offline")

        mv = videos.MusicVideos(SyncWorker(), streams=self.streams, search=broken, cache_file=None)
        got = []
        mv.found.connect(lambda uri, url: got.append((uri, url)))
        mv.request(SONG)
        self.assertEqual(got, [("yt:track:song1", "")])


class VideoFormat(unittest.TestCase):
    def test_asks_yt_dlp_for_a_light_video_only_stream(self):
        fmt = videos.VideoStreams()._format()
        self.assertIn("bestvideo[height<=720]", fmt)
        self.assertNotIn("bestaudio", fmt)


if __name__ == "__main__":
    unittest.main()
