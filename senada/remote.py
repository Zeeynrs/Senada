"""Your phone as a remote: a small web page on this computer, opened by scanning a QR code.

Off until switched on in Settings → Phone remote. Then Senada listens on the local network
(port 8765, or the next free one) and the page shows the song with play / pause, previous /
next, seeking, the volume and like. Every address carries a random key (kept in the settings,
so a phone's bookmark keeps working; "New link" makes another one and the old link stops),
so only someone with the QR code or the link can use it. No app on the phone, no account.

Listen together (Settings → Phone remote) gives friends a link of their own: on its page they
see the song, the queue and the lyrics, search YouTube Music and add songs to the queue with
their name. They cannot play, pause, skip, seek or change the volume, only songs they found
on that page can be added, and each phone (its address on the network) has at most
WAITING_MAX songs waiting at a time and searches at most once every SEARCH_EVERY seconds.
The guest link has its own key, so it can be renewed without touching the remote's.

The server runs on its own thread; commands go to the player on the Qt thread through a
queued signal, and the page reads a copy of the player's state made on the Qt thread.
"""

import json
import logging
import re
import secrets
import socket
import threading
import time
import urllib.parse
from collections import Counter, OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PySide6.QtCore import Property, QObject, Qt, Signal, Slot

from . import qrcode
from .i18n import tr
from .remote_guest_page import GUEST_PAGE
from .remote_page import PAGE

try:
    import segno
except ImportError:  # falls back to senada.qrcode
    segno = None

logger = logging.getLogger("senada.remote")

PORT = 8765
PORTS_TRIED = 10
COMMANDS = ("toggle", "next", "previous", "seek", "volume", "shuffle", "repeat", "like",
            "skip", "play_queue", "remove_queue", "clear_queue", "autoplay")
# listen together
NAME_MAX = 24        # characters of a guest's name
WAITING_MAX = 3      # songs one phone may have waiting in the queue
SEARCH_MAX = 20      # songs shown for a search
OFFERED_MAX = 400    # songs found for guests that they may add (the latest)
QUERY_MAX = 100      # characters of a search
SEARCH_EVERY = 1.0   # seconds between two searches from one phone


def search_tracks(query: str) -> list[dict]:
    """Songs on YouTube Music for a guest's search (blocking; one request, songs only)."""
    from . import ytmusic
    return ytmusic.search_tracks(query) or []


def guest_song(t: dict) -> dict:
    image = t.get("imageSmall") or t.get("image") or ""
    return {"uri": t.get("uri", ""), "name": t.get("name", ""), "artists": t.get("artists", ""),
            "image": image if image.startswith("https://") else "", "durationMs": int(t.get("durationMs") or 0)}


def clean_name(name) -> str:
    """A guest's name as shown in Senada: one line, short, and no markup (Qt would read it)."""
    name = re.sub(r"\s+", " ", re.sub(r"[<>]", "", str(name or ""))).strip()
    return name[:NAME_MAX].strip() or "Guest"


def lan_address() -> str:
    """This computer's address on the local network (no packet is sent)."""
    for target in ("10.255.255.255", "192.168.255.255", "172.31.255.255", "1.1.1.1"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect((target, 1))
                ip = s.getsockname()[0]
                if ip and not ip.startswith("127."):
                    return ip
        except OSError:
            continue
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip:
            return ip
    except OSError:
        pass
    return "127.0.0.1"


def page_html(role: str = "host") -> bytes:
    return (GUEST_PAGE if role == "guest" else PAGE).encode("utf-8")


def snapshot(state: dict, position: int) -> dict:
    image = state.get("imageLarge") or state.get("image") or ""
    return {
        "hasTrack": bool(state.get("hasTrack")), "name": state.get("name", ""), "artists": state.get("artists", ""),
        "album": state.get("album", ""), "image": image if image.startswith("http") else "",
        "isPlaying": bool(state.get("isPlaying")), "position": int(position or 0),
        "duration": int(state.get("durationMs") or 0), "volume": int(state.get("volume") or 0),
        "shuffle": bool(state.get("shuffle")), "repeat": state.get("repeat", "off"), "liked": bool(state.get("liked")),
    }


class _Handler(BaseHTTPRequestHandler):
    remote = None  # set on a subclass per server

    def log_message(self, fmt, *args):  # no console noise
        logger.debug("remote: " + fmt, *args)

    def _query(self) -> dict:
        return urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)

    def _role(self) -> str:
        """"host" (the remote's key), "guest" (the guest link's key), or "" (neither)."""
        key = (self._query().get("k") or [""])[0].encode("utf-8")
        if self.remote.host_on and secrets.compare_digest(key, self.remote.key.encode("utf-8")):
            return "host"
        if self.remote.party_on and secrets.compare_digest(key, self.remote.guest_key.encode("utf-8")):
            return "guest"
        return ""

    def _authorized(self) -> bool:
        return self._role() == "host"

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= 4096:
                return None
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return None
        return body if isinstance(body, dict) else None

    def _send(self, code, body: bytes, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = urllib.parse.urlsplit(self.path).path
        role = self._role()
        if not role:
            self._send(403, b"This link is not valid any more: scan the QR code in Senada again.", "text/plain; charset=utf-8")
        elif route == "/":
            self._send(200, page_html(role), "text/html; charset=utf-8")
        elif route == "/api/state":
            self._send(200, json.dumps(self.remote.state()).encode())
        elif route == "/api/queue":
            self._send(200, json.dumps(self.remote.queue_state()).encode())
        elif route == "/api/lyrics":
            self._send(200, json.dumps(self.remote.lyrics_state()).encode())
        elif route == "/api/search":
            query = (self._query().get("q") or [""])[0]
            found = self.remote.search(query, self.client_address[0])
            if found is None:
                self._send(429, json.dumps({"error": "One search at a time, please."}).encode())
            else:
                self._send(200, json.dumps({"tracks": found}).encode())
        else:
            self._send(404, b"{}")

    def do_POST(self):
        route = urllib.parse.urlsplit(self.path).path
        role = self._role()
        if route == "/api/request" and role:
            body = self._body()
            if body is None:
                self._send(400, b"{}")
                return
            # the phone is its address on the network (an id the page sends could be changed at will)
            code, answer = self.remote.request(body.get("uri"), body.get("name"), self.client_address[0])
            self._send(code, json.dumps(answer).encode())
            return
        if role != "host" or route != "/api/cmd":
            self._send(403, b"{}")
            return
        body = self._body()
        if body is None:
            self._send(400, b"{}")
            return
        cmd = body.get("cmd")
        if cmd not in COMMANDS:
            self._send(400, b"{}")
            return
        self.remote.command.emit(cmd, body.get("value"))
        self._send(200, b"{}")


class Remote(QObject):
    changed = Signal()
    toast = Signal(str)
    command = Signal(str, object)   # from the server thread, handled on the Qt thread
    requested = Signal(object, str, str)   # a guest's song, name and phone (server thread -> Qt thread)

    def __init__(self, player, settings, lyrics=None, parent=None):
        super().__init__(parent)
        self.player = player
        self.settings = settings
        self.lyrics = lyrics
        self._server = None
        self._thread = None
        self._port = 0
        self._lock = threading.Lock()
        self._snap = {}
        self._queue_snap = {"current": {}, "queue": [], "autoplay": False}
        self._lyrics_snap = {"status": "idle", "synced": False, "current": -1, "offset": 0, "lines": []}
        self._offered = OrderedDict()   # songs found for guests: uri -> track
        self._waiting = Counter()       # songs waiting in the queue, per guest's phone
        self._pending = Counter()       # songs asked for that are not in the queue yet
        self._searched = {}             # when each phone last searched (time.monotonic())
        self.command.connect(self._on_command, Qt.ConnectionType.QueuedConnection)
        self.requested.connect(self._on_request, Qt.ConnectionType.QueuedConnection)
        player.stateChanged.connect(self._refresh)
        player.positionChanged.connect(self._refresh)
        if hasattr(player, "queueChanged"):
            player.queueChanged.connect(self._refresh_queue)
        if hasattr(player, "autoplayChanged"):
            player.autoplayChanged.connect(self._refresh_queue)
        if lyrics is not None:
            lyrics.changed.connect(self._refresh_lyrics)
            lyrics.currentChanged.connect(self._refresh_lyrics)
            if hasattr(lyrics, "offsetChanged"):
                lyrics.offsetChanged.connect(self._refresh_lyrics)
        self._refresh()
        self._refresh_queue()
        self._refresh_lyrics()
        if self.host_on or self.party_on:
            self._start()

    # ---- the player's side --------------------------------------------------------------------

    @property
    def key(self) -> str:
        key = self.settings.get("remote_key")
        if not key:
            key = secrets.token_urlsafe(12)
            self.settings["remote_key"] = key
        return key

    @property
    def guest_key(self) -> str:
        key = self.settings.get("remote_guest_key")
        if not key:
            key = secrets.token_urlsafe(12)
            self.settings["remote_guest_key"] = key
        return key

    @property
    def host_on(self) -> bool:
        return bool(self.settings.get("remote"))

    @property
    def party_on(self) -> bool:
        return bool(self.settings.get("remote_party"))

    def state(self) -> dict:
        with self._lock:
            return dict(self._snap)

    def queue_state(self) -> dict:
        with self._lock:
            return dict(self._queue_snap)

    def lyrics_state(self) -> dict:
        with self._lock:
            return dict(self._lyrics_snap)

    def _refresh(self):
        snap = snapshot(self.player.state, self.player.position)
        snap["autoplay"] = bool(getattr(self.player, "autoplay", False))
        with self._lock:
            self._snap = snap
        self._refresh_queue()

    def _refresh_queue(self):
        st = self.player.state or {}
        upcoming = getattr(self.player, "queue", None) or []
        q_snap = {
            "current": {
                "uri": st.get("uri", ""),
                "name": st.get("name", ""),
                "artists": st.get("artists", ""),
                "hasTrack": bool(st.get("hasTrack")),
            },
            "queue": [
                {
                    "index": i,
                    "uri": t.get("uri", ""),
                    "name": t.get("name", ""),
                    "artists": t.get("artists", ""),
                    "durationMs": int(t.get("durationMs") or 0),
                    "addedBy": t.get("addedBy", ""),
                }
                for i, t in enumerate(upcoming) if isinstance(t, dict)
            ],
            "autoplay": bool(getattr(self.player, "autoplay", False)),
            "shuffle": bool(st.get("shuffle")),
            "repeat": st.get("repeat", "off"),
        }
        waiting = Counter(t.get("addedByDevice") for t in upcoming if isinstance(t, dict) and t.get("addedByDevice"))
        with self._lock:
            self._queue_snap = q_snap
            self._waiting = waiting

    def _refresh_lyrics(self):
        lyr = self.lyrics
        if lyr is None:
            data = {"status": "none", "synced": False, "current": -1, "offset": 0, "lines": []}
        else:
            lines = getattr(lyr, "lines", None) or []
            data = {
                "status": getattr(lyr, "status", "idle"),
                "synced": bool(getattr(lyr, "synced", False)),
                "current": int(getattr(lyr, "current", -1)),
                "offset": int(getattr(lyr, "offset", 0)),
                "lines": [
                    {"t": int(l.get("t") or 0), "text": str(l.get("text") or ""),
                     "sub": str(l.get("sub") or ""), "bg": str((l.get("bg") or {}).get("text") or "")}
                    for l in lines if isinstance(l, dict)
                ],
            }
        with self._lock:
            self._lyrics_snap = data

    def _on_command(self, cmd, value):
        p = self.player
        if cmd == "toggle":
            p.togglePlay()
        elif cmd == "next":
            p.next()
        elif cmd == "previous":
            p.previous()
        elif cmd == "seek" and isinstance(value, (int, float)):
            p.seek(int(value))
        elif cmd == "volume" and isinstance(value, (int, float)):
            p.setVolume(int(value))
        elif cmd == "shuffle":
            p.toggleShuffle()
        elif cmd == "repeat":
            p.cycleRepeat()
        elif cmd == "like":
            p.toggleLike()
        elif cmd == "skip" and isinstance(value, (int, float)) and hasattr(p, "skip"):
            p.skip(max(1, int(value)))
        elif cmd == "play_queue" and isinstance(value, (int, float)) and int(value) >= 0 and hasattr(p, "skip"):
            p.skip(int(value) + 1)
        elif cmd == "remove_queue" and isinstance(value, (int, float)) and hasattr(p, "removeFromQueue"):
            p.removeFromQueue(int(value))
        elif cmd == "clear_queue" and hasattr(p, "clearQueue"):
            p.clearQueue()
        elif cmd == "autoplay" and hasattr(p, "setAutoplay"):
            p.setAutoplay(bool(value) if isinstance(value, bool) else not getattr(p, "autoplay", False))

    # ---- listen together ---------------------------------------------------------------------

    def search(self, query, phone: str = "") -> list[dict] | None:
        """Songs for a guest's search (server thread), None when that phone searches too fast.
        Only songs found this way may be added afterwards."""
        query = str(query or "").strip()[:QUERY_MAX]
        if not query:
            return []
        now = time.monotonic()
        with self._lock:
            if phone and now - self._searched.get(phone, -SEARCH_EVERY) < SEARCH_EVERY:
                return None
            self._searched[phone] = now
        try:
            found = search_tracks(query)
        except Exception as e:  # noqa: BLE001 (no internet, YouTube Music changed): no songs
            logger.info("guest search failed: %s", e)
            return []
        songs = [t for t in found if isinstance(t, dict) and str(t.get("uri", "")).startswith("yt:track:")][:SEARCH_MAX]
        with self._lock:
            for t in songs:
                self._offered[t["uri"]] = dict(t)
                self._offered.move_to_end(t["uri"])
            while len(self._offered) > OFFERED_MAX:
                self._offered.popitem(last=False)
        return [guest_song(t) for t in songs]

    def request(self, uri, name, device) -> tuple[int, dict]:
        """A guest adds a song they found (server thread): (HTTP status, answer). device: the
        phone, its address on the network."""
        device = re.sub(r"[^\w.:-]", "", str(device))[:64] or "guest"
        with self._lock:
            track = self._offered.get(uri) if isinstance(uri, str) else None
            if track is None:
                return 400, {"error": "Search for the song first."}
            if self._waiting[device] + self._pending[device] >= WAITING_MAX:
                return 429, {"error": f"You have {WAITING_MAX} songs waiting. Add more when one has played."}
            self._pending[device] += 1
        self.requested.emit(dict(track), clean_name(name), device)
        return 200, {"ok": True}

    def _on_request(self, track, who, device):
        if hasattr(self.player, "addRequest"):
            self.player.addRequest(track, who, device)
            self.toast.emit(tr("{name} added “{song}”", name=who, song=track.get("name", "")))
        self._refresh_queue()   # the song now counts in the queue …
        with self._lock:        # … so it no longer has to count as asked for
            self._pending[device] = max(0, self._pending[device] - 1)

    # ---- the server ---------------------------------------------------------------------------

    def _start(self):
        if self._server is not None:
            return True
        _ = self.key  # made now, so the link is known before the first phone asks
        handler = type("Handler", (_Handler,), {"remote": self})
        for port in range(PORT, PORT + PORTS_TRIED):
            try:
                server = ThreadingHTTPServer(("0.0.0.0", port), handler)
                break
            except OSError:
                continue
        else:
            self.toast.emit(tr("The phone remote could not start: no free port"))
            return False
        server.daemon_threads = True
        self._server, self._port = server, port
        self._thread = threading.Thread(target=server.serve_forever, name="senada-remote", daemon=True)
        self._thread.start()
        logger.info("phone remote on port %d", port)
        return True

    def _sync_server(self) -> bool:
        """The server runs while the remote or listening together is on."""
        if self.host_on or self.party_on:
            return self._start()
        self._stop()
        return True

    def _stop(self):
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            if self._thread is not None:
                self._thread.join(timeout=2)
                self._thread = None
            self._server, self._port = None, 0

    def close(self):
        self._stop()

    # ---- QML ----------------------------------------------------------------------------------

    @Property(bool, notify=changed)
    def enabled(self):
        return self.host_on and self._server is not None

    @enabled.setter
    def enabled(self, on):
        on = bool(on)
        if on == self.enabled:
            return
        self.settings["remote"] = on
        if not self._sync_server():
            self.settings["remote"] = False
        self.changed.emit()

    @Property(bool, notify=changed)
    def party(self):
        """Listen together: friends add songs from their phones with the guest link."""
        return self.party_on and self._server is not None

    @party.setter
    def party(self, on):
        on = bool(on)
        if on == self.party:
            return
        self.settings["remote_party"] = on
        if on:
            _ = self.guest_key   # made now, so the link is known before the first phone asks
        if not self._sync_server():
            self.settings["remote_party"] = False
        self.changed.emit()

    def _link(self, key: str) -> str:
        return f"http://{lan_address()}:{self._port}/?k={key}" if self._port else ""

    @Property(str, notify=changed)
    def url(self):
        return self._link(self.key) if self.enabled else ""

    @Property(str, notify=changed)
    def guestUrl(self):
        return self._link(self.guest_key) if self.party else ""

    @Property(str, notify=changed)
    def qr(self):
        """The link as a QR code (an SVG data URI for an Image)."""
        return self._qr(self.url)

    @Property(str, notify=changed)
    def guestQr(self):
        return self._qr(self.guestUrl)

    @staticmethod
    def _qr(url: str) -> str:
        if not url:
            return ""
        if segno is not None:
            return segno.make(url, error="m").svg_data_uri(scale=6, border=2, dark="#000000", light="#ffffff")
        try:
            return qrcode.svg_data_uri(url, scale=6, border=2, dark="#000000", light="#ffffff")
        except ValueError:
            return ""

    @Slot()
    def refresh(self):
        """Re-evaluate the active LAN address and QR code (e.g. after switching Wi-Fi)."""
        self.changed.emit()

    @Slot()
    def newLink(self):
        """A new key: the old link (and phones that kept it) stop working."""
        self.settings["remote_key"] = secrets.token_urlsafe(12)
        self.changed.emit()

    @Slot()
    def newGuestLink(self):
        """A new guest key: friends with the old guest link can no longer add songs."""
        self.settings["remote_guest_key"] = secrets.token_urlsafe(12)
        self.changed.emit()
