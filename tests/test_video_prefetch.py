"""Offline tests for warming the next full-view music video and remembering its match."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from senada import videos
from senada.player import Player
from senada.streams import StreamError
from tests.test_music_videos import SONG, candidate
from tests.test_recovery import FakeEngine, FakeResolver, FakeStore, FakeStreams, SyncWorker


class DeferredWorker(SyncWorker):
    def __init__(self):
        super().__init__()
        self.jobs = []

    def run(self, fn, on_ok=None, on_err=None):
        self.jobs.append((fn, on_ok, on_err))

    def finish(self):
        super().run(*self.jobs.pop(0))


class Prefetch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache_file = Path(folder.name) / "music_videos.json"
        self.worker = DeferredWorker()
        self.search = Mock(return_value=[candidate("omv1", SONG["name"], SONG["artists"], 200000)])
        self.fetch = Mock(return_value="https://video/omv1")
        self.mv = self.make_videos()
        self.got = []
        self.mv.found.connect(lambda uri, url: self.got.append((uri, url)))

    def make_videos(self):
        addresses = {}

        def resolve(video_id):
            if video_id not in addresses:
                addresses[video_id] = self.fetch(video_id)
            return addresses[video_id]

        streams = Mock(spec=videos.VideoStreams)
        streams.cached.side_effect = addresses.get
        streams.resolve.side_effect = resolve
        return videos.MusicVideos(self.worker, streams=streams, search=self.search, cache_file=self.cache_file)

    def test_player_prefetches_only_when_enabled_and_next_request_uses_cached_address(self):
        first = {**SONG, "uri": "yt:track:first", "id": "first"}
        third = {**SONG, "uri": "yt:track:third", "id": "third"}
        player = Player(SyncWorker(), FakeEngine(), FakeResolver({}), {}, FakeStore(), None,
                        music_videos=self.mv)
        player.streams = FakeStreams({})
        player._queue = [first, SONG, third]
        player._queue_index = 0

        player._prefetch_next()
        self.assertEqual(self.worker.jobs, [])
        self.mv.setPrefetchEnabled(True)
        self.assertEqual(len(self.worker.jobs), 1)
        player._prefetch_next()
        self.assertEqual(len(self.worker.jobs), 1)
        self.worker.finish()
        self.assertEqual(self.got, [])

        player._queue_index = 1
        self.mv.request(player._queue[1])
        self.assertEqual(self.got, [(SONG["uri"], "https://video/omv1")])
        self.assertEqual(self.worker.jobs, [])
        self.search.assert_called_once()
        self.fetch.assert_called_once_with("omv1")

        self.mv.setPrefetchEnabled(False)
        player._prefetch_next()
        self.assertEqual(self.worker.jobs, [])

    def test_current_request_joins_a_pending_prefetch(self):
        self.mv.setPrefetchEnabled(True)
        self.mv.prefetch(SONG)
        self.mv.request(SONG)
        self.mv.request(SONG)
        self.assertEqual(len(self.worker.jobs), 1)
        self.worker.finish()
        self.assertEqual(self.got, [(SONG["uri"], "https://video/omv1")])
        self.search.assert_called_once()
        self.fetch.assert_called_once_with("omv1")

    def test_concurrent_requests_share_a_failed_lookup_and_can_retry(self):
        self.mv.request(SONG)
        self.mv.request(SONG)
        self.assertEqual(len(self.worker.jobs), 1)
        self.fetch.side_effect = StreamError("offline")
        self.worker.finish()
        self.assertEqual(self.got, [(SONG["uri"], "")])

        self.fetch.side_effect = None
        self.mv.request(SONG)
        self.worker.finish()
        self.assertEqual(self.got[-1], (SONG["uri"], "https://video/omv1"))
        self.search.assert_called_once()

    def test_matches_and_missing_videos_are_remembered_across_starts(self):
        missing = {**SONG, "uri": "yt:track:missing", "id": "missing"}
        self.mv.request(SONG)
        self.worker.finish()
        self.search.return_value = []
        self.mv.request(missing)
        self.worker.finish()
        self.assertEqual(json.loads(self.cache_file.read_text()), {SONG["uri"]: "omv1", missing["uri"]: ""})

        restarted = self.make_videos()
        restarted.found.connect(lambda uri, url: self.got.append((uri, url)))
        self.got.clear()
        self.search.reset_mock()
        restarted.request(SONG)
        self.worker.finish()
        restarted.request(missing)
        self.assertEqual(self.worker.jobs, [])
        self.search.assert_not_called()
        self.assertEqual(self.got, [(SONG["uri"], "https://video/omv1"), (missing["uri"], "")])

    def test_clear_cache_forgets_matches_on_disk_and_in_memory(self):
        self.mv.request(SONG)
        self.worker.finish()
        self.mv.clear_cache()
        self.assertFalse(self.cache_file.exists())

        self.search.return_value = []
        self.mv.request(SONG)
        self.worker.finish()
        self.assertEqual(self.got[-1], (SONG["uri"], ""))
        self.assertEqual(self.search.call_count, 2)

    def test_lookup_in_progress_cannot_restore_a_cleared_cache(self):
        self.mv.request(SONG)
        self.mv.clear_cache()
        self.worker.finish()
        self.assertFalse(self.cache_file.exists())
        self.assertEqual(self.got, [(SONG["uri"], "https://video/omv1")])

    def test_disk_cache_keeps_only_the_most_recent_matches(self):
        with patch.object(videos, "IDS_KEPT", 2):
            mv = self.make_videos()
            self.search.return_value = []
            for uri in ("yt:track:a", "yt:track:b", "yt:track:a", "yt:track:c"):
                mv.request({**SONG, "uri": uri})
                if self.worker.jobs:
                    self.worker.finish()
        self.assertEqual(json.loads(self.cache_file.read_text()), {"yt:track:a": "", "yt:track:c": ""})
