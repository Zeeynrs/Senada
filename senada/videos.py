"""Music videos behind the Desktop full view (qml/DeskBackdrop.qml, Settings → Player).

YouTube Music plays a song from its official audio upload, which has no picture but the cover.
Its music video is another upload: it is looked for with YouTube Music's video search, and the
best match is the official music video (OMV) of the same song and artist, of about the song's
length when there are several (a long one usually has an intro, which would put the pictures
out of step with the music). Lyric videos, live versions, covers and other songs are left out;
a song without a match keeps its cover as the background. Music files of your own are looked
up by their title and artist tags too.

The video plays silently next to the song from a video-only stream of at most 720p in H.264
(about 0.9 Mbit/s, which every decoder handles), looked up by yt-dlp like the songs' audio
(streams.StreamResolver).
"""

import logging

from PySide6.QtCore import QObject, Signal, Slot

from . import matching, ytmusic
from .lru import BoundedCache
from .streams import StreamResolver

logger = logging.getLogger("senada.videos")

VIDEO_FORMAT = "bestvideo[height<=720][vcodec^=avc1]/bestvideo[height<=720]/best[height<=720]"
OFFICIAL = "MUSIC_VIDEO_TYPE_OMV"
MIN_TITLE = 0.6         # how closely the video's title must name the song (0..1)
MIN_ARTIST = 0.7        # how closely its artist must be the song's (0..1)
OFFICIAL_POINTS = 2.0   # an official music video before an upload of the artist
LENGTH_WEIGHT = 1.0     # points lost per song length of difference in length
IDS_KEPT = 300          # songs whose video (or lack of one) is remembered


def _length_gap(song_ms: int, video_ms: int) -> float:
    """How far apart the lengths are, as a share of the song (0 when either is unknown)."""
    if not song_ms or not video_ms:
        return 0.0
    return abs(video_ms - song_ms) / song_ms


def pick(track: dict, candidates: list[dict]) -> str:
    """The video id of the music video of `track` among search results, or "" when none fits."""
    name = track.get("name") or ""
    source_artists = matching.split_artists(track.get("artists") or "") + matching.featured(name)
    source_tags = matching.version_tags(name)
    best, best_points = "", float("-inf")
    for c in candidates:
        title = c.get("name") or ""
        if matching.LYRIC_RE.search(title) or matching.version_tags(title) - source_tags:
            continue  # a lyric video, or another recording (live, cover, remix, …)
        artists = matching.split_artists(c.get("artists") or "")
        title_fit = matching.title_similarity(name, title, artists)
        artist_fit = matching.artist_similarity(source_artists, artists, title)
        if title_fit < MIN_TITLE or artist_fit < MIN_ARTIST:
            continue
        points = (title_fit + artist_fit
                  + (OFFICIAL_POINTS if c.get("videoType") == OFFICIAL else 0)
                  - LENGTH_WEIGHT * _length_gap(track.get("durationMs") or 0, c.get("durationMs") or 0))
        if points > best_points:
            best, best_points = c.get("id") or "", points
    return best


class VideoStreams(StreamResolver):
    """Video-only stream addresses (see StreamResolver for the caching and the waiting)."""

    def _format(self) -> str:
        return VIDEO_FORMAT


class MusicVideos(QObject):
    """Looks up the music video of a song off the UI thread; `found` gives its stream address."""

    found = Signal(str, str)  # song uri, video stream address ("" when there is no video to show)

    def __init__(self, worker, streams=None, search=ytmusic.search_tracks):
        super().__init__()
        self.worker = worker
        self.streams = streams or VideoStreams()
        self._search = search
        self._ids = BoundedCache(IDS_KEPT)  # song uri -> video id ("" when it has none)

    def _video_id(self, track: dict) -> str:
        uri = track.get("uri") or ""
        if track.get("videoType") == OFFICIAL and uri.startswith("yt:track:"):
            return uri.split(":", 2)[2]  # the music video itself is playing
        known = self._ids.get(uri)
        if known is not None:
            return known
        found = pick(track, self._search(matching.search_query(track), videos=True))
        self._ids[uri] = found
        return found

    @Slot("QVariantMap")
    def request(self, track):
        uri = (track or {}).get("uri") or ""
        if not uri:
            return
        if not track.get("name") or not track.get("artists"):
            self.found.emit(uri, "")  # e.g. a music file of your own without tags: nothing to look for
            return

        def fetch():
            video_id = self._video_id(track)
            if not video_id:
                logger.info("no music video for %s", uri)
                return ""
            logger.info("music video for %s: %s", uri, video_id)
            return self.streams.resolve(video_id)

        def failed(error):
            logger.info("no music video for %s: %s", uri, error)
            self.found.emit(uri, "")

        self.worker.run(fetch, lambda url: self.found.emit(uri, url or ""), failed)
