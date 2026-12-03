"""Listen together: friends open a guest link on their phone and add songs to the queue
(senada/remote.py, senada/remote_guest_page.py, Player.addRequest)."""

import json
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

from PySide6.QtCore import QCoreApplication, QObject, Signal

from senada import remote
from senada.player import Player
from tests.test_playback_extras import SyncWorker
from tests.test_recovery import FakeEngine, FakeResolver, FakeStore, FakeStreams, song

APP = QCoreApplication.instance() or QCoreApplication([])

FOUND = [
    {"uri": "yt:track:aaa", "name": "Best Part", "artists": "Daniel Caesar", "imageSmall": "https://i.ytimg.com/a.jpg",
     "durationMs": 209000},
    {"uri": "yt:track:bbb", "name": "Untitled", "artists": "Rex Orange County", "durationMs": 135000},
    {"uri": "local:file:C:/Users/me/secret.mp3", "name": "Mine", "artists": "Me"},   # never offered to guests
]


class Settings(dict):
    def __getitem__(self, key):
        return self.get(key)


class FakePlayer(QObject):
    stateChanged = Signal()
    positionChanged = Signal()
    queueChanged = Signal()

    def __init__(self):
        super().__init__()
        self.state = {"hasTrack": True, "isPlaying": True, "name": "Now", "artists": "Someone", "durationMs": 1000}
        self.position = 0
        self.queue = []
        self.calls = []

    def togglePlay(self): self.calls.append("toggle")

    def addRequest(self, track, who, device):
        self.calls.append(("request", track["uri"], who))
        self.queue.append({**track, "addedBy": who, "addedByDevice": device})
        self.queueChanged.emit()


def until(check, seconds=3):
    end = time.time() + seconds
    while not check() and time.time() < end:
        APP.processEvents()
        time.sleep(0.01)
    return check()


class Guests(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.object(remote, "PORT", 18785),
                  mock.patch.object(remote, "search_tracks", return_value=FOUND)):
            p.start()
            self.addCleanup(p.stop)
        self.player = FakePlayer()
        self.settings = Settings(remote=False, remote_key="", remote_party=False, remote_guest_key="")
        self.r = remote.Remote(self.player, self.settings)
        self.addCleanup(self._close_remote)
        self.r.party = True
        self.base = f"http://127.0.0.1:{self.r._port}"
        self.guest = self.settings["remote_guest_key"]

    def _close_remote(self):
        self.r.close()
        APP.processEvents()

    def get(self, path, key=None):
        sep = "&" if "?" in path else "?"
        return urllib.request.urlopen(f"{self.base}{path}{sep}k={key or self.guest}", timeout=5)

    def post(self, path, body, key=None):
        req = urllib.request.Request(f"{self.base}{path}?k={key or self.guest}", data=json.dumps(body).encode(),
                                     method="POST")
        return urllib.request.urlopen(req, timeout=5)

    def request(self, uri, name="Ani", device="phone-1"):
        return self.post("/api/request", {"uri": uri, "name": name, "device": device})

    def test_on_and_off_and_its_own_link(self):
        self.assertTrue(self.r.party)
        self.assertTrue(self.settings["remote_party"])
        self.assertGreaterEqual(len(self.guest), 12)
        self.assertIn(f"?k={self.guest}", self.r.guestUrl)
        self.assertEqual(self.r.url, "")   # the remote itself is still off
        page = self.get("/").read().decode()
        self.assertIn("Listen together", page)
        self.r.party = False
        self.assertFalse(self.settings["remote_party"])
        self.assertEqual(self.r.guestUrl, "")

    def test_guests_see_the_song_but_cannot_control_it(self):
        state = json.loads(self.get("/api/state").read())
        self.assertEqual(state["name"], "Now")
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post("/api/cmd", {"cmd": "toggle"})
        self.assertEqual(e.exception.code, 403)
        self.assertEqual(self.player.calls, [])

    def test_the_owners_link_is_not_a_guest_link(self):
        # the remote is off: its key opens nothing, even while guests are welcome
        self.r.newLink()
        with self.assertRaises(urllib.error.HTTPError):
            self.get("/api/state", key=self.settings["remote_key"])

    def test_search_offers_songs_from_the_catalog_only(self):
        found = json.loads(self.get("/api/search?q=caesar").read())
        self.assertEqual([t["uri"] for t in found["tracks"]], ["yt:track:aaa", "yt:track:bbb"])
        self.assertEqual(found["tracks"][0]["image"], "https://i.ytimg.com/a.jpg")

    def test_a_guest_adds_a_song_found_with_their_name(self):
        self.get("/api/search?q=caesar")
        answer = json.loads(self.request("yt:track:aaa", name="  Ani <3  ").read())
        self.assertTrue(answer["ok"])
        self.assertTrue(until(lambda: self.player.calls == [("request", "yt:track:aaa", "Ani 3")]))
        queue = json.loads(self.get("/api/queue").read())["queue"]
        self.assertEqual(queue[0]["addedBy"], "Ani 3")
        self.assertNotIn("addedByDevice", queue[0])   # the phone's id stays with Senada

    def test_only_songs_from_a_search(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.request("local:file:C:/Users/me/secret.mp3")
        self.assertEqual(e.exception.code, 400)
        with self.assertRaises(urllib.error.HTTPError):
            self.request("yt:track:never-searched")
        self.assertEqual(self.player.calls, [])

    def test_three_songs_waiting_per_phone(self):
        # a phone is its address on the Wi-Fi: a page that sends another id each time is still one phone
        self.get("/api/search?q=x")
        for i in range(3):
            self.request("yt:track:aaa", device=f"made-up-{i}")
        self.assertTrue(until(lambda: len(self.player.queue) == 3))
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.request("yt:track:bbb", device="made-up-4")
        self.assertEqual(e.exception.code, 429)
        self.assertIn("error", json.loads(e.exception.read()))
        code, _ = self.r.request("yt:track:bbb", "Bo", "192.168.1.20")   # another phone still can
        self.assertEqual(code, 200)
        self.assertTrue(until(lambda: len(self.player.queue) == 4))

    def test_a_name_is_needed_kept_short_and_plain(self):
        self.get("/api/search?q=x")
        self.r.request("yt:track:aaa", "", "192.168.1.21")
        self.r.request("yt:track:bbb", "x" * 80, "192.168.1.22")
        self.r.request("yt:track:aaa", '<img src="http://x.y/z">Bo', "192.168.1.23")
        self.assertTrue(until(lambda: len(self.player.calls) == 3))
        self.assertEqual(self.player.calls[0][2], "Guest")
        self.assertEqual(len(self.player.calls[1][2]), remote.NAME_MAX)
        self.assertNotIn("<", self.player.calls[2][2])   # shown in Senada: no markup

    def test_searching_too_fast_waits(self):
        self.get("/api/search?q=one")
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get("/api/search?q=two")
        self.assertEqual(e.exception.code, 429)

    def test_broken_requests_are_refused(self):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.r._port, timeout=5)
        conn.putrequest("POST", f"/api/request?k={self.guest}")
        conn.putheader("Content-Length", "-1")
        conn.endheaders()
        self.assertEqual(conn.getresponse().status, 400)
        conn.close()
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get("/api/state", key="%C3%A9t%C3%A9")   # "\u00e9t\u00e9": not a key, and no crash
        self.assertEqual(e.exception.code, 403)

    def test_a_new_guest_link_stops_the_old_one(self):
        old = self.guest
        self.r.newGuestLink()
        with self.assertRaises(urllib.error.HTTPError):
            self.get("/api/state", key=old)
        self.get("/api/state", key=self.settings["remote_guest_key"])


class Requests(unittest.TestCase):
    def player(self):
        # every song plays (a match and a stream), so the queue does not move on by itself
        matches = {f"spotify:track:{n}": {"v": n, "s": 100} for n in "abc"}
        p = Player(SyncWorker(), FakeEngine(), FakeResolver(matches), {}, FakeStore(), None)
        p.streams = FakeStreams({n: f"https://stream/{n}" for n in "abc"})
        return p

    def test_with_nothing_playing_the_song_plays(self):
        p = self.player()
        p.addRequest(song("a"), "Ani", "phone-1")
        self.assertEqual(p.state.get("uri"), "spotify:track:a")

    def test_otherwise_it_waits_at_the_end_with_the_name(self):
        p = self.player()
        p._start_queue([song("a"), song("b")], 0)
        p.addRequest(song("c"), "Ani", "phone-1")
        self.assertEqual([t["uri"] for t in p.queue], ["spotify:track:b", "spotify:track:c"])
        self.assertEqual((p.queue[-1]["addedBy"], p.queue[-1]["addedByDevice"]), ("Ani", "phone-1"))


if __name__ == "__main__":
    unittest.main()
