"""Direct audio stream addresses for YouTube Music tracks.

Handing mpv a watch link makes its yt-dlp hook look the stream up when the track starts,
which takes many seconds (about 8 on Windows) before any sound. Here yt-dlp is run by
Senada itself — in-process with the Python module when available and at least as new as
the yt-dlp executable (avoiding process spawn and PyInstaller self-unpacking on every
song), falling back to the executable otherwise — off the UI thread and ahead of time for
the next track; mpv then gets the finished address and starts almost at once. Addresses
stay valid for a few hours, so they are kept in memory until shortly before they expire.

YouTube holds a stream back (HTTP 403) for the length of the skippable ad its player would
show, about 5 seconds after the address is issued; yt-dlp reports that as "available_at".
The visionOS player gets no such ad and needs no JavaScript challenge, so it is asked
first: full quality, usable at once, in about half the time. If that ever stops working,
yt-dlp's default players are used and the address is only handed out once it works.
"""

import json
import logging
import os
import re
import subprocess
import threading
import time
import zipfile

from .childproc import kill_tree
from .config import AUDIO_FORMATS, NO_WINDOW, format_for_quality

logger = logging.getLogger("senada.streams")

AUDIO_FORMAT = AUDIO_FORMATS["best"]
# tried in order: the quick player first, then yt-dlp's own default choice
PLAYER_ARGS = (["--extractor-args", "youtube:player_client=visionos"], [])
PLAYER_CLIENTS = ({"youtube": {"player_client": ["visionos"]}}, {})
MAX_HOLD = 12         # longest wait (seconds) for an address that is not usable yet
TIMEOUT = 30          # seconds before a stuck yt-dlp lookup is stopped
VERSION_TIMEOUT = 10  # seconds for the one-time `yt-dlp --version` check
DEFAULT_TTL = 3600    # when the address does not say when it expires
FRESH_MARGIN = 1800   # an address must stay valid this long to be used for a new playback
CACHE_LIMIT = 300
POOL_LIMIT = 2        # idle YoutubeDL instances kept per (format, client, deno) key


# YouTube's answer when it is limiting a network for a while ("confirm you're not a bot", HTTP 429):
# every song fails the same way then, so trying other uploads or the next songs only makes it worse
BLOCKED_RE = re.compile(r"not a bot|HTTP Error 429|Too Many Requests", re.I)

_version_lock = threading.Lock()
_exe_versions: dict[tuple[str, int, int], str] = {}
_prefer_exe_logged: set[tuple[str, str]] = set()


def is_blocked(message) -> bool:
    return bool(BLOCKED_RE.search(str(message or "")))


class StreamError(Exception):
    pass


def watch_url(video_id: str) -> str:
    return f"https://music.youtube.com/watch?v={video_id}"


class _SilentLogger:
    def debug(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        pass


def _version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", str(version or "")))


def _import_yt_dlp():
    try:
        import yt_dlp
        return yt_dlp
    except ImportError:
        return None


def _module_version(yt_dlp) -> str:
    ver_mod = getattr(yt_dlp, "version", None)
    return str(getattr(ver_mod, "__version__", "") or "")


def _exe_version(ytdlp_path: str) -> str:
    """Version reported by the yt-dlp executable, cached by path, mtime and size."""
    try:
        st = os.stat(ytdlp_path)
        key = (ytdlp_path, st.st_mtime_ns, st.st_size)
    except OSError:
        key = (ytdlp_path, 0, 0)
    with _version_lock:
        if key in _exe_versions:
            return _exe_versions[key]
        version = ""
        # Linux standalone yt-dlp is a Python zipapp: reading version.py avoids a ~2s process start
        try:
            if zipfile.is_zipfile(ytdlp_path):
                with zipfile.ZipFile(ytdlp_path) as zf:
                    txt = zf.read("yt_dlp/version.py").decode("utf-8", "replace")
                m = re.search(r"__version__\s*=\s*['\"]([^'\"]+)['\"]", txt)
                if m:
                    version = m.group(1).strip()
        except (OSError, KeyError, zipfile.BadZipFile):
            pass
        if not version:
            try:
                res = subprocess.run(
                    [ytdlp_path, "--version"],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    timeout=VERSION_TIMEOUT, creationflags=NO_WINDOW,
                )
                lines = (res.stdout or "").strip().splitlines()
                if res.returncode == 0 and lines:
                    version = lines[0].strip()
            except (OSError, subprocess.SubprocessError):
                pass
        _exe_versions[key] = version
        return version


def _choose_inproc(ytdlp_path: str | None):
    """The yt_dlp module when it should be used in-process, or None to use the executable."""
    yt_dlp = _import_yt_dlp()
    if yt_dlp is None:
        return None
    if not ytdlp_path:
        return yt_dlp
    mod_ver = _module_version(yt_dlp)
    exe_ver = _exe_version(ytdlp_path)
    if mod_ver and exe_ver and _version_tuple(exe_ver) > _version_tuple(mod_ver):
        pair = (exe_ver, mod_ver)
        if pair not in _prefer_exe_logged:
            _prefer_exe_logged.add(pair)
            logger.info("yt-dlp executable (%s) is newer than module (%s): using executable", exe_ver, mod_ver)
        return None
    return yt_dlp


class StreamResolver:
    def __init__(self, quality: str = "best"):
        self._lock = threading.Lock()
        self._cache: dict[str, dict] = {}              # video id -> {"url", "expires", "available"}
        self._running: dict[str, threading.Event] = {}  # lookups in progress
        self._pool: dict[tuple, list] = {}              # (format, attempt, deno) -> idle YoutubeDL instances
        self.quality = str(quality or "best").lower()

    def set_quality(self, quality: str) -> None:
        q = str(quality or "best").lower()
        if q != self.quality:
            self.quality = q
            with self._lock:
                self._cache.clear()
                stale = [ydl for items in self._pool.values() for ydl in items]
                self._pool.clear()
            for ydl in stale:
                self._close_ydl(ydl)

    def warm(self) -> None:
        """Import yt_dlp and prepare one instance off the UI thread so the first song is fast."""
        try:
            from .engine import find_tool
            yt_dlp = _choose_inproc(find_tool("yt-dlp"))
            if yt_dlp is None:
                return
            deno = find_tool("deno")
            fmt = self._format()
            key = (fmt, 0, deno or "")
            with self._lock:
                if self._pool.get(key):
                    return
            ydl = yt_dlp.YoutubeDL(self._ydl_opts(fmt, PLAYER_CLIENTS[0], deno))
            self._return_ydl(key, ydl)
        except Exception as e:
            logger.debug("yt-dlp warmup skipped: %s", e)

    def cached(self, video_id: str) -> str | None:
        """The stream address if one is known, usable now and still valid long enough to play."""
        now = time.time()
        with self._lock:
            entry = self._cache.get(video_id)
            if entry and entry["available"] <= now and entry["expires"] - now > FRESH_MARGIN:
                return entry["url"]
        return None

    def forget(self, video_id: str) -> None:
        with self._lock:
            self._cache.pop(video_id, None)

    def resolve(self, video_id: str) -> str:
        """The stream address, looked up with yt-dlp when needed (blocking: call off the UI thread)."""
        while True:
            url = self.cached(video_id)
            if url:
                return url
            with self._lock:
                running = self._running.get(video_id)
                if running is None:
                    running = self._running[video_id] = threading.Event()
                    break
            running.wait(TIMEOUT + 5)  # the same track is already being looked up (prefetch): share it
            url = self.cached(video_id)
            if url:
                return url
            if running.is_set():
                raise StreamError("yt-dlp found no audio stream")
        try:
            url, available = self._fetch(video_id)
            expires = re.search(r"[?&/]expire[=/](\d{9,})", url)
            with self._lock:
                self._cache.pop(video_id, None)
                self._cache[video_id] = {"url": url, "available": available,
                                         "expires": int(expires.group(1)) if expires else time.time() + DEFAULT_TTL}
                for old in list(self._cache)[: max(0, len(self._cache) - CACHE_LIMIT)]:
                    del self._cache[old]
            hold = available - time.time()
            if hold > 0:  # opening it earlier only gets HTTP 403
                time.sleep(min(hold, MAX_HOLD))
            return url
        finally:
            with self._lock:
                self._running.pop(video_id, None)
            running.set()

    def _format(self) -> str:
        """The yt-dlp format to ask for (a subclass may want a video stream, see videos.py)."""
        return format_for_quality(self.quality)

    def _ydl_opts(self, fmt: str, extractor_args: dict, deno: str | None) -> dict:
        opts = {
            "format": fmt,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "socket_timeout": 10,
            "no_color": True,
            "logger": _SilentLogger(),
        }
        if extractor_args:
            opts["extractor_args"] = {k: {ek: list(ev) for ek, ev in v.items()}
                                      for k, v in extractor_args.items()}
        if deno:
            opts["js_runtimes"] = {"deno": {"path": deno}}
        return opts

    @staticmethod
    def _close_ydl(ydl) -> None:
        close = getattr(ydl, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass

    def _checkout_ydl(self, yt_dlp, key: tuple, fmt: str, extractor_args: dict, deno: str | None):
        with self._lock:
            items = self._pool.get(key)
            if items:
                return items.pop()
        return yt_dlp.YoutubeDL(self._ydl_opts(fmt, extractor_args, deno))

    def _return_ydl(self, key: tuple, ydl) -> None:
        discard = False
        with self._lock:
            items = self._pool.setdefault(key, [])
            if len(items) < POOL_LIMIT:
                items.append(ydl)
            else:
                discard = True
        if discard:
            self._close_ydl(ydl)

    @staticmethod
    def _extract_stream(info) -> tuple[str, float]:
        if not isinstance(info, dict):
            raise StreamError("yt-dlp found no audio stream")
        entry = info
        if not entry.get("url"):
            req = entry.get("requested_formats")
            if isinstance(req, (list, tuple)) and req and isinstance(req[0], dict):
                entry = req[0]
        url = entry.get("url")
        if not url:
            raise StreamError("yt-dlp found no audio stream")
        try:
            available = float(entry.get("available_at") or info.get("available_at") or 0)
        except (TypeError, ValueError):
            available = 0.0
        return url, available

    def _run_inproc(self, yt_dlp, attempt_idx: int, extractor_args: dict,
                    deno: str | None, video_id: str) -> tuple[str, float]:
        fmt = self._format()
        key = (fmt, attempt_idx, deno or "")
        ydl = self._checkout_ydl(yt_dlp, key, fmt, extractor_args, deno)
        expected_err = getattr(getattr(yt_dlp, "utils", None), "YoutubeDLError", None)
        if not (isinstance(expected_err, type) and issubclass(expected_err, BaseException)):
            expected_err = ()

        done = threading.Event()
        abandoned = threading.Event()
        outcome: dict = {}

        def extract():
            reusable = False
            try:
                outcome["info"] = ydl.extract_info(watch_url(video_id), download=False)
                reusable = True
            except expected_err as e:
                outcome["expected"] = e
                reusable = True
            except Exception as e:
                outcome["unexpected"] = e
            finally:
                if reusable and not abandoned.is_set():
                    self._return_ydl(key, ydl)
                else:
                    self._close_ydl(ydl)
                done.set()

        threading.Thread(target=extract, name="senada-ytdlp", daemon=True).start()
        if not done.wait(TIMEOUT):
            abandoned.set()
            logger.warning("yt-dlp took over %ss for %s: stopped", TIMEOUT, video_id)
            raise StreamError(f"yt-dlp timed out after {TIMEOUT}s")
        if "unexpected" in outcome:
            raise outcome["unexpected"]
        if "expected" in outcome:
            raise StreamError(str(outcome["expected"])[:200])
        return self._extract_stream(outcome.get("info"))

    def _fetch_inproc(self, yt_dlp, deno: str | None, video_id: str) -> tuple[str, float]:
        started, problem = time.monotonic(), "yt-dlp found no audio stream"
        for idx, extractor_args in enumerate(PLAYER_CLIENTS):
            try:
                found = self._run_inproc(yt_dlp, idx, extractor_args, deno, video_id)
            except StreamError as e:
                problem = str(e)
                logger.info("yt-dlp %s failed for %s: %s", PLAYER_ARGS[idx], video_id, e)
                continue
            logger.info("stream for %s in %.1fs (in-process)", video_id, time.monotonic() - started)
            return found
        raise StreamError(problem)

    def _fetch_subprocess(self, ytdlp: str | None, video_id: str) -> tuple[str, float]:
        if not ytdlp:
            raise StreamError("yt-dlp was not found")
        started, problem = time.monotonic(), "yt-dlp found no audio stream"
        for extra in PLAYER_ARGS:
            try:
                found = self._run(ytdlp, extra, video_id)
            except StreamError as e:
                problem = str(e)
                logger.info("yt-dlp %s failed for %s: %s", extra, video_id, e)
                continue
            logger.info("stream for %s in %.1fs", video_id, time.monotonic() - started)
            return found
        raise StreamError(problem)

    def _fetch(self, video_id: str) -> tuple[str, float]:
        """(stream address, unix time from which it works)."""
        from .engine import find_tool
        ytdlp = find_tool("yt-dlp")
        yt_dlp = _choose_inproc(ytdlp)
        if yt_dlp is not None:
            try:
                return self._fetch_inproc(yt_dlp, find_tool("deno"), video_id)
            except StreamError:
                raise
            except Exception as e:
                logger.warning("in-process yt-dlp failed unexpectedly for %s, falling back to executable: %s",
                               video_id, e)
        return self._fetch_subprocess(ytdlp, video_id)

    def _run(self, ytdlp: str, extra: list[str], video_id: str) -> tuple[str, float]:
        cmd = [ytdlp, "--no-warnings", "--no-playlist", "--socket-timeout", "10", *extra,
               "-f", self._format(), "-O", "%(.{url,available_at})j", watch_url(video_id)]
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        except OSError as e:
            raise StreamError(f"yt-dlp could not be started: {e}") from e
        watchdog = threading.Timer(TIMEOUT, self._stop_stuck, args=(proc, video_id))
        watchdog.daemon = True
        watchdog.start()
        found, said = {}, []
        try:
            for line in proc.stdout:
                line = line.strip()
                if line.startswith("{"):
                    try:
                        found = json.loads(line)
                    except ValueError:
                        found = {}
                    if found.get("url"):
                        break  # the answer is here: no need to wait for yt-dlp to shut down
                elif line:
                    said.append(line)
        finally:
            # yt-dlp needs a moment to exit; that must not delay playback
            threading.Thread(target=self._reap, args=(proc, watchdog), daemon=True).start()
        if not found.get("url"):
            raise StreamError((said[-1] if said else "yt-dlp found no audio stream")[:200])
        try:
            available = float(found.get("available_at") or 0)
        except (TypeError, ValueError):
            available = 0.0
        return found["url"], available

    @staticmethod
    def _stop_stuck(proc, video_id):
        logger.warning("yt-dlp took over %ss for %s: stopped", TIMEOUT, video_id)
        kill_tree(proc)

    @staticmethod
    def _reap(proc, watchdog):
        try:
            proc.stdout.read()
            proc.wait()
        except (OSError, ValueError):
            pass
        finally:
            watchdog.cancel()
            proc.stdout.close()
