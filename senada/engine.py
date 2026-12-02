"""Local audio engine: a headless mpv driven over its JSON IPC.

mpv plays YouTube Music audio with no ads on the system output: normally from a stream
address Senada already looked up (see streams.py), else from a watch link through mpv's own
yt-dlp hook. The next track can be lined up in mpv's playlist so it starts without a gap.
The IPC endpoint is a Unix socket on Linux and a named pipe on Windows;
QLocalSocket speaks both, and runs on the Qt event loop so no reader thread is needed.
"""

import atexit
import functools
import json
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalSocket

from .childproc import popen_tied, release
from .config import BIN_DIR, CACHE_DIR, IS_WINDOWS, LOG_DIR, NO_WINDOW, format_for_quality
from .i18n import tr
from .logs import MPV_LOG_FILE

logger = logging.getLogger("senada.engine")

CONNECT_TRIES = 60       # x 100 ms while mpv starts up
MAX_PENDING = 50         # commands kept while not connected yet
MAX_RESTARTS = 3         # mpv started again after it stopped by itself, before giving up


# ---- equalizer ---------------------------------------------------------------------------
# A lavfi filter graph: a pre-gain that makes room for the boosts, a low shelf, four peaking
# bands, a high shelf, and a limiter that catches what still goes over full scale. Every band
# is in the graph even at 0 dB so that its gain can be changed later by a filter command.

EQ_LABEL = "senada-eq"
# (filter, centre frequency in Hz, extra options) per band, in the order of effects.BANDS
EQ_BANDS = (("bass", 60, ""), ("equalizer", 150, ":t=o:w=1.3"), ("equalizer", 400, ":t=o:w=1.3"),
            ("equalizer", 1000, ":t=o:w=1.2"), ("equalizer", 2000, ":t=o:w=1.5"), ("treble", 15000, ""))


def eq_preamp(gains_db) -> float:
    """dB taken off before the bands: half the largest boost (the limiter handles the rest)."""
    return -round(max(0.0, *gains_db) / 2, 2) or 0.0  # (never "-0")


def eq_graph(gains_db) -> str:
    bands = ",".join(f"{kind}@b{i}=f={freq}{extra}:g={g:g}"
                     for i, ((kind, freq, extra), g) in enumerate(zip(EQ_BANDS, gains_db)))
    return f"volume@pre=volume={eq_preamp(gains_db):g}dB,{bands},alimiter@limit=limit=1:level=0"


def eq_commands(gains_db) -> list[tuple[str, str, str]]:
    """(filter, command, value) that set the running graph to these gains."""
    return ([("volume@pre", "volume", f"{eq_preamp(gains_db):g}dB")]
            + [(f"{kind}@b{i}", "g", f"{g:g}") for i, ((kind, _f, _x), g) in enumerate(zip(EQ_BANDS, gains_db))])


# ---- loudness and silence ------------------------------------------------------------------
# EBU R128 loudness to -14 LUFS (the level YouTube and most streaming services play at), true
# peaks under -1.5 dBFS, so a song mastered loud no longer jumps out after a quiet one.
# loudnorm works at 192 kHz; the audio goes back to 48 kHz right after it.
NORM_LABEL = "senada-norm"
NORM_GRAPH = "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"
# silencedetect only reports a stretch below -50 dB that lasted 1.5 s; the audio passes untouched.
# Senada then plays through the silence fast (see _on_silence) instead of cutting it out:
# cutting it would leave mpv's position behind the song's own clock, and the lyrics with it.
SILENCE_LABEL = "senada-silence"
SILENCE_GRAPH = "silencedetect=n=-50dB:d=1.5"
SKIP_SPEED = 8.0  # mpv's time stretcher mutes above 8x anyway

# ---- karaoke: the voice taken out -------------------------------------------------------------
# A voice is mixed in the middle, the same in both channels, and so are the bass and the kick.
# The song is split in three (steep 4-pole crossovers, so little of the voice leaks around):
#   below 180 Hz       as it is, so the beat stays
#   180 Hz - 7.5 kHz   the voice's range: each channel minus the other, which takes out what is
#                      in the very centre (about -52 dB) and keeps what is not, at a level close
#                      to the song's (the middle no longer drags it down and dulls it)
#   above 7.5 kHz      as it is, so cymbals and the song's air stay bright
# A limiter catches the peaks the difference can make. What is not in the centre stays (reverb,
# wide backing vocals), and a mono song keeps only its bass and its highs.
KARAOKE_LABEL = "senada-karaoke"
KARAOKE_GRAPH = ("asplit=3[voice][bass][air];"
                 "[voice]highpass=f=180,highpass=f=180,lowpass=f=7500,lowpass=f=7500,"
                 "pan=stereo|c0=c0-c1|c1=c1-c0[sides];"
                 "[bass]lowpass=f=180,lowpass=f=180[low];"
                 "[air]highpass=f=7500,highpass=f=7500[high];"
                 "[sides][low][high]amix=inputs=3:normalize=0,alimiter=limit=0.97:level=0")


def filter_chain(normalize: bool, skip_silence: bool, eq_gains, karaoke: bool = False) -> str:
    """mpv's audio filter list for these effects ("" for none). Silence is looked for in the
    song as it is, before loudness is evened out (that could lift a near-silence above the line).
    The voice is taken out before the loudness is evened out, so what is left plays as loud."""
    chain = []
    if skip_silence:
        chain.append(f"@{SILENCE_LABEL}:lavfi=[{SILENCE_GRAPH}]")
    if karaoke:
        chain.append(f"@{KARAOKE_LABEL}:lavfi=[{KARAOKE_GRAPH}]")
    if normalize:
        chain.append(f"@{NORM_LABEL}:lavfi=[{NORM_GRAPH}]")
    if eq_gains is not None:
        chain.append(f"@{EQ_LABEL}:lavfi=[{eq_graph(eq_gains)}]")
    return ",".join(chain)


def find_tool(name: str) -> str | None:
    """A helper program (mpv, yt-dlp): bundled copy first, then PATH, then usual install places."""
    exe = name + (".exe" if IS_WINDOWS else "")
    candidates = [BIN_DIR / exe]
    found = shutil.which(name)
    if found:
        candidates.append(Path(found))
    if IS_WINDOWS:
        local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        candidates += [local / "Programs" / name / exe, Path.home() / "scoop" / "shims" / exe,
                       Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / name / exe]
    else:
        candidates += [Path("/usr/bin") / name, Path("/usr/local/bin") / name, Path.home() / ".local" / "bin" / name]
    return next((str(p) for p in candidates if p.is_file()), None)


@functools.lru_cache(maxsize=4)
def mpv_has_option(mpv_bin: str, option: str) -> bool:
    """Whether this mpv knows `--option` (an unknown one would stop it from starting)."""
    try:
        res = subprocess.run([mpv_bin, "--no-config", "--list-options"], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=5, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return False
    return any(line.split()[:1] == [f"--{option}"] for line in res.stdout.splitlines())


def filter_audio_devices(raw: list[dict], active_id: str = "auto") -> list[dict]:
    """Turn mpv's audio-device-list into clean output sinks, omitting redundant low-level backends."""
    items = []
    for d in raw or []:
        if not isinstance(d, dict):
            continue
        dev_id = str(d.get("name") or d.get("id") or "").strip()
        if not dev_id:
            continue
        desc = str(d.get("description") or dev_id).strip()
        items.append({"id": dev_id, "description": desc})

    has_rich = any(
        d["id"].startswith(("pipewire/", "pulse/", "wasapi/", "coreaudio/", "avfoundation/"))
        for d in items
    )
    pw_descs = {d["description"] for d in items if d["id"].startswith("pipewire/")}
    noisy_prefixes = ("alsa/surround", "alsa/sysdefault", "alsa/front", "alsa/iec958")
    dummy_ids = {"openal", "sdl", "sndio", "jack", "pipewire", "pulse", "alsa", "wasapi", "coreaudio"}

    filtered = []
    for d in items:
        dev_id = d["id"]
        if dev_id in ("auto", active_id):
            filtered.append(d)
            continue
        if dev_id in dummy_ids:
            continue
        if has_rich and dev_id.startswith(noisy_prefixes):
            continue
        if has_rich and dev_id.startswith("alsa/") and not dev_id.startswith("alsa/hdmi"):
            continue
        if dev_id.startswith("pulse/") and d["description"] in pw_descs:
            continue
        filtered.append(d)
    return filtered


def parse_audio_device_help(text: str) -> list[dict]:
    """Parse `mpv --audio-device=help` stdout into [{name, description}]."""
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line.startswith("'") or "'" not in line[1:]:
            continue
        end_id = line.find("'", 1)
        dev_id = line[1:end_id]
        desc = dev_id
        rest = line[end_id + 1:].strip()
        if rest.startswith("(") and rest.endswith(")"):
            desc = rest[1:-1].strip() or dev_id
        out.append({"name": dev_id, "description": desc})
    return out


class AudioEngine(QObject):
    positionChanged = Signal(int)    # position in ms
    durationChanged = Signal(int)    # duration in ms
    stateChanged = Signal(bool)      # is_playing
    trackEnded = Signal()            # track finished playing
    loadFailed = Signal()            # the file could not be opened or broke off
    errorOccurred = Signal(str)
    audioDevicesChanged = Signal(list)
    audioDeviceChanged = Signal(str)

    def __init__(self, parent=None, tag=""):
        """tag: names a second mpv next to the first (the crossfade's), with its own IPC
        endpoint and log file."""
        super().__init__(parent)
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self.tag = tag
        name = f"senada-mpv-{os.getpid()}" + (f"-{tag}" if tag else "")
        if IS_WINDOWS:
            self.ipc_path = rf"\\.\pipe\{name}"
        else:
            # short path: Unix sockets are limited to ~108 characters
            runtime = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
            self.ipc_path = os.path.join(runtime, f"{name}.sock")
        self.proc = None
        self._buf = b""
        self._pending: list[bytes] = []
        self._tries = 0
        self._is_playing = False
        self._paused = False
        self._idle = True  # mpv with nothing loaded reports pause=false, which isn't "playing"
        self._last_pos_ms = 0
        self._pos_step = 0       # emit the position only after it moved this many ms (0: every update)
        self._emitted_pos = -1
        self._job = None         # Windows job object that ends mpv together with Senada
        self._quitting = False
        self._exit_reported = False  # the user was told this mpv stopped
        self._restarts = 0
        self._duration_ms = 0
        self._queued = ""    # url appended to mpv's playlist, played by mpv itself when the current file ends
        self._queued_start = 0  # where the queued file starts (ms): a favorite part
        self._advanced = ""  # queued url mpv has already moved on to; the next play() of it is a no-op
        self._eq: list[float] | None = None  # equalizer band gains in dB (see effects.py), None: no equalizer
        self._karaoke = False    # the voice taken out (KARAOKE_GRAPH)
        self._eq_built = False   # mpv has the equalizer filter
        self._eq_stale = False   # gains changed by filter commands since the filter was built
        self._af_built = False   # mpv has a filter list (equalizer, loudness, silence)
        self._normalize = False  # even out loudness between songs
        self._skip_silence = False
        self._skipping = False   # playing through a silence at SKIP_SPEED
        self._speed = 1.0
        self._keep_pitch = True
        self._audio_device = "auto"  # the output the user picked (Senada's audio menu)
        self._audio_devices: list[dict] = []
        # mpv's own device names, once it has listed them (None: not yet). A picked output that is
        # not among them (headphones unplugged, a monitor's speakers off, new drivers) would make
        # every song fail: mpv uses the system default until it is back.
        self._present_devices: set[str] | None = None
        self._mpv_device = "auto"  # what mpv was told to use
        self._now_url, self._now_start = "", 0  # the file playing, to start again on another output
        self._device_retry = ""  # that file was started again once already
        self._quality = "best"

        self.sock = QLocalSocket(self)
        self.sock.connected.connect(self._on_connected)
        self.sock.readyRead.connect(self._on_ready_read)
        self.sock.errorOccurred.connect(self._on_socket_error)
        self.sock.disconnected.connect(lambda: QTimer.singleShot(300, self._check_mpv))
        self._retry = QTimer(self)
        self._retry.setInterval(100)
        self._retry.setSingleShot(True)
        self._retry.timeout.connect(self._try_connect)

        self._start_mpv()
        atexit.register(self.quit)

    # ---- process & connection ---------------------------------------------------

    def _start_mpv(self):
        if not IS_WINDOWS and os.path.exists(self.ipc_path):
            try:
                os.remove(self.ipc_path)
            except OSError:
                pass

        mpv_bin = find_tool("mpv")
        if not mpv_bin:
            self._fail(tr("mpv was not found. Install mpv (Windows: put mpv.exe in Senada's bin/ folder or on PATH)."))
            return
        cmd = [
            mpv_bin,
            "--idle=yes",
            "--no-video",
            "--no-terminal",
            f"--input-ipc-server={self.ipc_path}",
            "--ytdl=yes",
            f"--ytdl-format={format_for_quality(self._quality)}",
            # Network streams use cache-secs as well as the general readahead limit.
            "--cache-secs=45",
            "--demuxer-readahead-secs=45",
            "--demuxer-max-bytes=8MiB",
            "--demuxer-max-back-bytes=2MiB",
            "--demuxer-donate-buffer=no",
            "--audio-pitch-correction=yes",
            "--gapless-audio=weak",
            "--prefetch-playlist=yes",  # opens the queued next track while the current one is ending
        ]
        # mpv 0.42 opens web addresses with its new libcurl backend, which on Windows can hang on a
        # YouTube stream without ever timing out (silence, no error); FFmpeg's networking does not
        if mpv_has_option(mpv_bin, "curl-enabled"):
            cmd.append("--curl-enabled=no")
        # stream addresses Senada resolved itself never go through the (slow) yt-dlp hook
        # (the pattern is matched against the address after its "https://")
        script_opts = ["ytdl_hook-exclude=^[^/]*googlevideo%.com/"]
        ytdlp = find_tool("yt-dlp")
        if ytdlp:
            script_opts.append(f"ytdl_hook-ytdl_path={ytdlp}")
        cmd.append("--script-opts=" + ",".join(script_opts))
        if LOG_DIR.is_dir():
            log = MPV_LOG_FILE.with_name(f"mpv-{self.tag}.log") if self.tag else MPV_LOG_FILE
            cmd.append(f"--log-file={log}")  # rewritten each start
        logger.info("starting mpv: %s (yt-dlp: %s)", mpv_bin, ytdlp)
        self._exit_reported = False
        try:
            # tied to Senada: mpv ends with it even after a crash or a kill
            self.proc, self._job = popen_tied(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                              stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
        except OSError as e:
            self._fail(tr("Could not start mpv: {error}", error=e))
            return
        self._tries = 0
        self._retry.start()

    def _try_connect(self):
        if self.sock.state() != QLocalSocket.LocalSocketState.UnconnectedState:
            return
        self._tries += 1
        self.sock.connectToServer(self.ipc_path)

    def _on_socket_error(self, _err):
        if self.sock.state() == QLocalSocket.LocalSocketState.ConnectedState:
            return
        self._check_mpv()

    def _check_mpv(self):
        """Not connected (any more): wait for mpv to open its IPC endpoint, or say that it stopped."""
        # (during errorOccurred the socket may not be back to "unconnected" yet: only skip when connected)
        if self._quitting or self.proc is None or self.sock.state() == QLocalSocket.LocalSocketState.ConnectedState:
            return
        code = self.proc.poll()
        if code is not None:
            self._on_mpv_exit(code)
        elif self._tries < CONNECT_TRIES:
            self._retry.start()  # mpv hasn't opened its IPC endpoint yet
        else:
            logger.error("mpv runs but its IPC endpoint %s never opened", self.ipc_path)
            self._fail(tr("Could not connect to the audio engine."))

    def _on_mpv_exit(self, code):
        """mpv stopped by itself (crashed, or was closed): tell the user once; the next command
        starts it again (see _ensure_running)."""
        if self._exit_reported:
            return
        self._exit_reported = True
        self._retry.stop()
        logger.error("mpv stopped with exit code %s (its log: %s)", code, MPV_LOG_FILE)
        self._idle, self._is_playing = True, False
        self.stateChanged.emit(False)
        self._fail(tr("The audio engine (mpv) stopped unexpectedly (code {code}). Press play to try again. "
                      "Details: {path}", code=code, path=str(LOG_DIR)))

    def _ensure_running(self):
        """Start mpv again when it stopped by itself, so pressing play brings the sound back."""
        if self._quitting or self.proc is None or self.proc.poll() is None or self._restarts >= MAX_RESTARTS:
            return
        self._restarts += 1
        logger.warning("mpv had stopped (exit code %s): starting it again", self.proc.returncode)
        self._retry.stop()
        self.sock.abort()
        self._pending.clear()  # meant for the mpv that is gone
        release(self._job)
        self._job = None
        self._advanced = self._queued = ""
        self._start_mpv()

    def _on_connected(self):
        logger.info("connected to mpv")
        self._restarts = 0
        for cmd in (["observe_property", 1, "time-pos"],
                    ["observe_property", 2, "pause"],
                    ["observe_property", 3, "duration"],
                    ["observe_property", 4, "idle-active"],
                    ["observe_property", 5, f"af-metadata/{SILENCE_LABEL}"],
                    ["observe_property", 6, "audio-device-list"],
                    ["observe_property", 7, "audio-device"],
                    # mpv 0.39+ would add itself to the Windows media controls next to Senada
                    # (smtc.py), and media keys could reach mpv instead of Senada's queue
                    # (an older mpv answers with an error, which is ignored)
                    ["set_property", "media-controls", False]):
            self._send_command(cmd)
        # a new mpv knows nothing of the output yet: tell it once it has listed the devices
        self._mpv_device, self._present_devices = "auto", None
        if self._audio_device != "auto":
            self._mpv_device = self._audio_device
            self._send_command(["set_property", "audio-device", self._audio_device])
        # a new mpv (first start, or started again) has none of the effects yet
        self._eq_built = self._af_built = False
        self._apply_tempo()
        self._apply_filters()
        pending, self._pending = self._pending, []
        for line in pending:
            self.sock.write(line)
        self.sock.flush()

    def _fail(self, msg: str):
        logger.error(msg)
        # emitted later so the player has connected its slots by then
        QTimer.singleShot(0, lambda: self.errorOccurred.emit(msg) if not self._quitting else None)

    # ---- position updates ------------------------------------------------------------

    def set_position_step(self, ms: int):
        """mpv reports the position ~16 times a second. While nobody is looking at Senada,
        passing on only every `ms` milliseconds is enough (lyrics, MPRIS) and saves the
        work every update causes in the interface. 0 passes on every update."""
        self._pos_step = max(0, int(ms))
        if self._pos_step == 0 and self._emitted_pos != self._last_pos_ms:
            self._emitted_pos = self._last_pos_ms  # catch up at once when the window comes back
            self.positionChanged.emit(self._last_pos_ms)

    def _on_time_pos(self, ms: int):
        self._last_pos_ms = ms
        # seeks and new tracks jump by more than the step, so they still come through at once
        if self._pos_step and self._emitted_pos >= 0 and abs(ms - self._emitted_pos) < self._pos_step:
            return
        self._emitted_pos = ms
        self.positionChanged.emit(ms)

    # ---- protocol -------------------------------------------------------------------

    def _send_command(self, cmd_args):
        self._ensure_running()
        line = (json.dumps({"command": cmd_args}) + "\n").encode("utf-8")
        if self.sock.state() == QLocalSocket.LocalSocketState.ConnectedState:
            self.sock.write(line)
            self.sock.flush()
        elif len(self._pending) < MAX_PENDING:
            self._pending.append(line)

    def _on_ready_read(self):
        self._buf += bytes(self.sock.readAll())
        *lines, self._buf = self._buf.split(b"\n")
        for line in lines:
            if not line.strip():
                continue
            try:
                self._handle_message(json.loads(line))
            except (ValueError, UnicodeDecodeError):
                pass

    def _handle_message(self, msg: dict):
        event = msg.get("event")
        if event == "property-change":
            name = msg.get("name")
            data = msg.get("data")
            if name == "time-pos" and data is not None:
                self._on_time_pos(int(data * 1000))
            elif name == "pause":
                self._paused = bool(data)
                self._update_playing()
            elif name == "idle-active":
                self._idle = bool(data)
                self._update_playing()
            elif name == "duration" and data is not None:
                d_ms = int(data * 1000)
                self._duration_ms = d_ms
                self.durationChanged.emit(d_ms)
            elif name == f"af-metadata/{SILENCE_LABEL}":
                self._on_silence(data)
            elif name == "audio-device-list" and isinstance(data, list):
                self._present_devices = {str(d.get("name") or "") for d in data if isinstance(d, dict)}
                self._audio_devices = filter_audio_devices(data, self._audio_device)
                self._apply_audio_device()
                self.audioDevicesChanged.emit(list(self._audio_devices))
            elif name == "audio-device" and data:
                self.audioDeviceChanged.emit(str(data))

        elif event == "end-file":
            self._end_skip()  # a silence at the end of a song is no reason to rush the next one
            reason = msg.get("reason")
            if reason == "eof" and self._queued:
                # mpv is already starting the queued file: playback goes on without a gap
                self._now_url, self._now_start = self._queued, self._queued_start
                self._advanced, self._queued = self._queued, ""
                self._duration_ms = 0  # the next file reports its own
                self.trackEnded.emit()
            elif reason in ("eof", "stop"):
                self._is_playing = False
                self.stateChanged.emit(False)
                if reason == "eof":
                    self.trackEnded.emit()
            elif reason == "error":
                error = msg.get("file_error", "unknown error")
                logger.info("mpv could not play the file (%s)", error)
                self._advanced = self._queued = ""
                if self._retry_on_default_output(str(error)):
                    return
                self.loadFailed.emit()

        elif event == "playback-restart":  # a file started (or a seek finished)
            self._idle = False
            self._end_skip()
            self._update_playing()
            if self._eq_stale:
                # a gapless next file in another sample rate rebuilds the filter from its
                # original graph: give it the current gains again
                self._send_eq_gains()

    def _update_playing(self):
        playing = not self._paused and not self._idle
        if playing != self._is_playing:
            self._is_playing = playing
            self.stateChanged.emit(playing)

    def _on_silence(self, meta):
        """silencedetect's latest report: a silence began (start only) or ended (start and end).
        It comes about half a second before that audio is heard, so the speed changes in time."""
        meta = meta if isinstance(meta, dict) else {}
        silent = "lavfi.silence_start" in meta and "lavfi.silence_end" not in meta
        if silent and self._skip_silence and not self._skipping:
            self._skipping = True
            self._send_command(["set_property", "speed", SKIP_SPEED])
        elif not silent:
            self._end_skip()

    def _end_skip(self):
        if self._skipping:
            self._skipping = False
            self._send_command(["set_property", "speed", self._speed])

    # ---- public API -------------------------------------------------------------------

    @property
    def idle(self) -> bool:
        """Nothing loaded: stopped at the end of the queue, or before the first song."""
        return self._idle

    @staticmethod
    def _loadfile(url: str, flags: str, start_ms: int = 0):
        """mpv's loadfile command. A start position goes along as an option of that file alone,
        with named arguments: mpv 0.38 moved the options one place on in the plain form."""
        if start_ms > 0:
            return {"name": "loadfile", "url": url, "flags": flags, "options": {"start": f"{start_ms / 1000:.3f}"}}
        return ["loadfile", url, flags]

    def play(self, url: str, start_ms: int = 0):
        """Play `url` now, from `start_ms` into it (0: from the beginning)."""
        if url and url == self._advanced:  # mpv moved on to this queued file by itself: it is playing
            self._advanced = ""
            if self._duration_ms:
                self.durationChanged.emit(self._duration_ms)
            self._send_command(["set_property", "pause", False])
            return
        self._advanced = self._queued = ""  # "replace" drops the rest of mpv's playlist
        self._duration_ms = 0
        self._last_pos_ms = max(0, int(start_ms))
        if self._eq_stale:
            self._apply_filters()  # between songs a rebuilt filter is not heard
        # not the stream address itself: it is long and carries this network's IP address
        logger.info("play %s", "direct stream" if "googlevideo.com/" in url else url)
        self._now_url, self._now_start = url, max(0, int(start_ms))
        self._device_retry = ""
        self._send_command(self._loadfile(url, "replace", int(start_ms)))
        self._send_command(["set_property", "pause", False])

    def queue_next(self, url: str, start_ms: int = 0):
        """Line up the file mpv plays by itself, gapless, when the current one ends ("" for none),
        from `start_ms` into it."""
        start_ms = max(0, int(start_ms)) if url else 0
        if url == self._queued and start_ms == self._queued_start:
            return
        if self._queued:
            self._send_command(["playlist-clear"])  # keeps only the file that is playing
        self._queued, self._queued_start = url, start_ms
        if url:
            self._send_command(self._loadfile(url, "append", start_ms))

    def pause(self):
        self._send_command(["set_property", "pause", True])

    def resume(self):
        self._send_command(["set_property", "pause", False])

    def toggle(self):
        self._send_command(["cycle", "pause"])

    def seek(self, ms: int):
        self._send_command(["seek", max(0, ms / 1000.0), "absolute"])

    def set_volume(self, pct: int):
        self._send_command(["set_property", "volume", max(0, min(100, pct))])

    def audio_devices(self) -> list[dict]:
        return list(self._audio_devices)

    def audio_device(self) -> str:
        return self._audio_device

    def set_audio_device(self, device_id: str):
        dev = str(device_id or "auto").strip() or "auto"
        self._audio_device = dev
        self._mpv_device = ""  # picked just now: tell mpv even when it seems to know
        self._apply_audio_device()

    def _output_for_mpv(self) -> str:
        """The picked output while it is there, else the system default."""
        dev = self._audio_device
        if dev == "auto" or self._present_devices is None or dev in self._present_devices:
            return dev
        return "auto"

    def _apply_audio_device(self):
        dev = self._output_for_mpv()
        if dev == self._mpv_device:
            return
        if dev != self._audio_device:
            logger.info("audio output %s is not there: playing on the system default", self._audio_device)
        elif self._mpv_device == "auto" and dev != "auto":
            logger.info("audio output %s is back", dev)
        self._mpv_device = dev
        self._send_command(["set_property", "audio-device", dev])

    def _retry_on_default_output(self, error: str) -> bool:
        """The picked output would not open (gone without mpv noticing yet): play the same file
        again on the system default rather than giving up on the song. True when it does."""
        if ("audio output" not in error or self._mpv_device in ("auto", "")
                or not self._now_url or self._device_retry == self._now_url):
            return False
        logger.info("audio output %s would not open: playing on the system default", self._mpv_device)
        self._mpv_device = "auto"
        self._present_devices = set()  # until mpv lists its devices again
        self._device_retry = self._now_url
        self._send_command(["set_property", "audio-device", "auto"])
        self._send_command(self._loadfile(self._now_url, "replace", self._now_start))
        self._send_command(["set_property", "pause", False])
        return True

    def probe_audio_devices(self) -> list[dict]:
        if self._audio_devices:
            return list(self._audio_devices)
        mpv_bin = find_tool("mpv")
        if not mpv_bin:
            return []
        try:
            res = subprocess.run([mpv_bin, "--no-config", "--audio-device=help"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace",
                                 timeout=5, creationflags=NO_WINDOW)
            self._audio_devices = filter_audio_devices(parse_audio_device_help(res.stdout), self._audio_device)
        except (OSError, subprocess.SubprocessError):
            pass
        return list(self._audio_devices)

    def set_quality(self, quality: str):
        self._quality = str(quality or "best").lower()
        self._send_command(["set_property", "ytdl-format", format_for_quality(self._quality)])

    # ---- audio effects ----------------------------------------------------------------

    def set_tempo(self, speed: float, keep_pitch: bool):
        """Play faster or slower; without keep_pitch the key follows the speed like a record."""
        speed, keep_pitch = float(speed), bool(keep_pitch)
        if (speed, keep_pitch) != (self._speed, self._keep_pitch):
            self._speed, self._keep_pitch = speed, keep_pitch
            self._apply_tempo()

    def _apply_tempo(self):
        self._skipping = False  # the chosen speed also ends a skip through a silence
        self._send_command(["set_property", "audio-pitch-correction", self._keep_pitch])
        self._send_command(["set_property", "speed", self._speed])

    def set_normalize(self, on: bool):
        """Even out loudness between songs (see NORM_GRAPH)."""
        if bool(on) != self._normalize:
            self._normalize = bool(on)
            self._apply_filters()

    def set_skip_silence(self, on: bool):
        """Play through long silences fast (see SILENCE_GRAPH)."""
        if bool(on) != self._skip_silence:
            self._skip_silence = bool(on)
            if not on:
                self._end_skip()
            self._apply_filters()

    def set_karaoke(self, on: bool):
        """Take the singer's voice out (see KARAOKE_GRAPH)."""
        if bool(on) != self._karaoke:
            self._karaoke = bool(on)
            self._apply_filters()

    def set_equalizer(self, gains_db: list[float] | None):
        """Band gains in dB (one per EQ_BANDS entry), or None to take the equalizer out.

        Once the filter is in, new gains go to the running filter as filter commands: the
        sound goes on without the gap that rebuilding the filter would make on every step
        of a dragged slider."""
        gains = [round(float(g), 2) for g in gains_db] if gains_db else None
        if gains == self._eq:
            return
        self._eq = gains
        if gains is not None and self._eq_built:
            self._send_eq_gains()
            self._eq_stale = True
        else:
            self._apply_filters()

    def _apply_filters(self):
        """Give mpv the whole filter list for the current effects (it replaces the old one)."""
        self._eq_stale = False
        chain = filter_chain(self._normalize, self._skip_silence, self._eq, self._karaoke)
        if not chain:
            if self._af_built:
                self._send_command(["af", "clr", ""])
            self._af_built = self._eq_built = False
            return
        self._send_command(["af", "set", chain])
        self._af_built = True
        self._eq_built = self._eq is not None

    def _send_eq_gains(self):
        for target, command, arg in eq_commands(self._eq):
            self._send_command(["af-command", EQ_LABEL, command, arg, target])

    def stop(self):
        self._advanced = self._queued = ""
        self._send_command(["stop"])
        self._is_playing = False
        self.stateChanged.emit(False)

    def quit(self):
        if self._quitting:
            return
        self._quitting = True
        atexit.unregister(self.quit)
        self._retry.stop()
        proc = self.proc
        if proc is None:
            return
        try:
            if self.sock.state() == QLocalSocket.LocalSocketState.ConnectedState:
                self._send_command(["quit"])
                if self.sock.bytesToWrite():
                    self.sock.waitForBytesWritten(200)
                self.sock.disconnectFromServer()
            else:
                proc.terminate()
        except (RuntimeError, OSError):  # the socket or process may already be gone
            pass
        try:
            proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        except OSError:
            pass
        finally:
            release(self._job)
            self._job = None
        self.proc = None
        if not IS_WINDOWS and os.path.exists(self.ipc_path):
            try:
                os.remove(self.ipc_path)
            except OSError:
                pass
