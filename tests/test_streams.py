"""Offline tests for senada/streams.py: in-process yt-dlp lookups, warm pooling, timeouts,
unexpected-error fallback, missing module fallback, and exe-vs-module version preference.
Run: python -m unittest tests/test_streams.py"""

import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import types
import unittest
import zipfile
from unittest import mock

from senada import streams
from senada.streams import StreamError, StreamResolver


def make_zipapp(path, version="2026.11.23", header=b"#!/usr/bin/env python3\n"):
    path.write_bytes(header)
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("__main__.py", "import yt_dlp\n")
        archive.writestr("yt_dlp/__init__.py", "from . import version\n")
        archive.writestr("yt_dlp/version.py", f"__version__ = {version!r}\n")
        archive.writestr("yt_dlp/lazy.py", f"version = {version!r}\n")
    path.chmod(0o755)


class FakeYoutubeDLError(Exception):
    pass


class FakeDownloadError(FakeYoutubeDLError):
    pass


def make_fake_yt_dlp(version="2026.11.23", factory=None):
    """Build a minimal stand-in for the yt_dlp package."""
    mod = types.ModuleType("yt_dlp")
    mod.version = types.SimpleNamespace(__version__=version)
    mod.utils = types.SimpleNamespace(YoutubeDLError=FakeYoutubeDLError, DownloadError=FakeDownloadError)
    mod.YoutubeDL = factory
    return mod


class FakeYDL:
    """Reusable fake YoutubeDL recording options, calls, and concurrent access."""

    def __init__(self, opts, handler, instances):
        self.opts = opts
        self._handler = handler
        self.calls = []
        self.closed = False
        self._busy = False
        self.overlap_detected = False
        instances.append(self)

    def extract_info(self, url, download=False):
        if self._busy:
            self.overlap_detected = True
        self._busy = True
        try:
            self.calls.append((url, download))
            return self._handler(self, url)
        finally:
            self._busy = False

    def close(self):
        self.closed = True


class StreamsInProcessTests(unittest.TestCase):
    def setUp(self):
        streams._exe_versions.clear()
        streams._prefer_exe_logged.clear()

    def _tools(self, ytdlp="/bin/yt-dlp", deno="/bin/deno"):
        return lambda name: {"yt-dlp": ytdlp, "deno": deno}.get(name)

    def test_inproc_success_reuses_warm_instance_and_passes_options(self):
        instances = []

        def handler(ydl, url):
            vid = url.split("v=")[-1]
            return {"url": f"https://rr.googlevideo.com/audio/{vid}?expire={int(time.time()) + 7200}"}

        fake_mod = make_fake_yt_dlp(
            version="2026.11.23",
            factory=lambda opts: FakeYDL(opts, handler, instances),
        )
        resolver = StreamResolver(quality="high")
        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"), \
             mock.patch.object(resolver, "_run", side_effect=AssertionError("subprocess should not run")):
            u1 = resolver.resolve("vid1")
            u2 = resolver.resolve("vid2")
            u1_cached = resolver.resolve("vid1")

        self.assertIn("/audio/vid1?", u1)
        self.assertIn("/audio/vid2?", u2)
        self.assertEqual(u1_cached, u1)
        # Same warm instance reused across both lookups; cached vid1 made no extra call
        self.assertEqual(len(instances), 1)
        self.assertEqual(len(instances[0].calls), 2)
        opts = instances[0].opts
        self.assertEqual(opts["format"], "bestaudio[abr<=160]/bestaudio/best")
        self.assertEqual(opts["extractor_args"], {"youtube": {"player_client": ["visionos"]}})
        self.assertEqual(opts["js_runtimes"], {"deno": {"path": "/bin/deno"}})
        self.assertTrue(opts["noplaylist"])
        self.assertTrue(opts["quiet"])
        self.assertTrue(opts["no_warnings"])
        self.assertTrue(opts["no_color"])
        self.assertEqual(opts["socket_timeout"], 10)

    def test_omits_js_runtimes_when_deno_absent(self):
        instances = []
        fake_mod = make_fake_yt_dlp(
            factory=lambda opts: FakeYDL(opts, lambda ydl, url: {"url": "https://audio/ok"}, instances),
        )
        resolver = StreamResolver()
        with mock.patch("senada.engine.find_tool", side_effect=self._tools(deno=None)), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"):
            self.assertEqual(resolver.resolve("vid1"), "https://audio/ok")
        self.assertNotIn("js_runtimes", instances[0].opts)

    def test_second_client_attempt_and_available_at_hold(self):
        instances = []
        now = time.time()

        def handler(ydl, url):
            if ydl.opts.get("extractor_args"):
                raise FakeDownloadError("ERROR: [youtube] vid1: visionos unavailable")
            return {"url": "https://audio/default", "available_at": now + 2.0}

        fake_mod = make_fake_yt_dlp(factory=lambda opts: FakeYDL(opts, handler, instances))
        resolver = StreamResolver()
        slept = []
        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"), \
             mock.patch.object(streams.time, "sleep", side_effect=slept.append):
            url = resolver.resolve("vid1")

        self.assertEqual(url, "https://audio/default")
        self.assertEqual(len(instances), 2)
        self.assertIn("extractor_args", instances[0].opts)
        self.assertNotIn("extractor_args", instances[1].opts)
        self.assertEqual(len(slept), 1)
        self.assertGreater(slept[0], 0)
        self.assertLessEqual(slept[0], streams.MAX_HOLD)

    def test_expected_yt_dlp_error_raises_stream_error_without_subprocess(self):
        instances = []

        def handler(ydl, url):
            raise FakeDownloadError("ERROR: [youtube] gone: Video unavailable")

        fake_mod = make_fake_yt_dlp(factory=lambda opts: FakeYDL(opts, handler, instances))
        resolver = StreamResolver()
        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"), \
             mock.patch.object(resolver, "_run", side_effect=AssertionError("should not fall back")):
            with self.assertRaises(StreamError) as ctx:
                resolver.resolve("gone")
        self.assertIn("ERROR:", str(ctx.exception))
        self.assertIn("Video unavailable", str(ctx.exception))

    def test_set_quality_clears_cache_and_closes_pooled_instances(self):
        instances = []
        fake_mod = make_fake_yt_dlp(
            factory=lambda opts: FakeYDL(opts, lambda ydl, url: {"url": "https://audio/ok"}, instances),
        )
        resolver = StreamResolver(quality="best")
        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"):
            resolver.resolve("vid1")
            self.assertEqual(len(instances), 1)
            self.assertFalse(instances[0].closed)
            resolver.set_quality("medium")
            self.assertTrue(instances[0].closed)
            self.assertEqual(resolver._pool, {})
            resolver.resolve("vid1")
        self.assertEqual(len(instances), 2)
        self.assertEqual(instances[1].opts["format"], "bestaudio[abr<=128]/bestaudio/best")

    def test_timeout_bounds_stuck_extraction_and_does_not_block_later_lookups(self):
        instances = []
        release_stuck = threading.Event()
        started_stuck = threading.Event()

        def handler(ydl, url):
            if "stuck" in url:
                started_stuck.set()
                release_stuck.wait(5)
                return {"url": "https://audio/too-late"}
            return {"url": "https://audio/fast"}

        fake_mod = make_fake_yt_dlp(factory=lambda opts: FakeYDL(opts, handler, instances))
        resolver = StreamResolver()
        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"), \
             mock.patch.object(streams, "TIMEOUT", 0.05):
            t0 = time.monotonic()
            with self.assertRaises(StreamError) as ctx:
                resolver.resolve("stuck")
            elapsed = time.monotonic() - t0
            self.assertTrue(started_stuck.is_set())
            self.assertIn("timed out", str(ctx.exception))
            self.assertLess(elapsed, 1.0)

            # While the stuck threads are still blocked, a new lookup succeeds immediately
            url = resolver.resolve("fast")
            self.assertEqual(url, "https://audio/fast")

        # Let stuck threads finish and verify their abandoned instances were closed, not pooled
        release_stuck.set()
        time.sleep(0.05)
        abandoned = [inst for inst in instances if any("stuck" in u for u, _ in inst.calls)]
        self.assertTrue(abandoned)
        self.assertTrue(all(inst.closed for inst in abandoned))

    def test_unexpected_error_falls_back_to_subprocess(self):
        instances = []

        def broken(ydl, url):
            raise RuntimeError("unexpected internal bug")

        fake_mod = make_fake_yt_dlp(factory=lambda opts: FakeYDL(opts, broken, instances))
        resolver = StreamResolver()
        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"), \
             mock.patch.object(resolver, "_run", return_value=("https://audio/subproc", 0.0)) as mock_run:
            url = resolver.resolve("vid1")

        self.assertEqual(url, "https://audio/subproc")
        mock_run.assert_called_once()
        # Broken instance must be closed and not returned to the pool
        self.assertTrue(instances[0].closed)
        self.assertEqual(resolver._pool, {})

    def test_unexpected_constructor_error_falls_back_to_subprocess(self):
        fake_mod = make_fake_yt_dlp(factory=mock.Mock(side_effect=TypeError("bad opts")))
        resolver = StreamResolver()
        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"), \
             mock.patch.object(resolver, "_run", return_value=("https://audio/subproc", 0.0)) as mock_run:
            self.assertEqual(resolver.resolve("vid1"), "https://audio/subproc")
        mock_run.assert_called_once()

    def test_module_missing_uses_subprocess(self):
        resolver = StreamResolver()
        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=None), \
             mock.patch.object(resolver, "_run", return_value=("https://audio/subproc", 0.0)) as mock_run:
            self.assertEqual(resolver.resolve("vid1"), "https://audio/subproc")
        mock_run.assert_called_once()

    def test_module_missing_and_no_executable_raises_stream_error(self):
        resolver = StreamResolver()
        with mock.patch("senada.engine.find_tool", return_value=None), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=None):
            with self.assertRaises(StreamError):
                resolver.resolve("vid1")

    def test_concurrent_lookups_never_share_same_ydl_instance(self):
        instances = []
        barrier = threading.Barrier(2, timeout=2)

        def handler(ydl, url):
            barrier.wait()
            return {"url": f"https://audio/{url.split('v=')[-1]}"}

        fake_mod = make_fake_yt_dlp(factory=lambda opts: FakeYDL(opts, handler, instances))
        resolver = StreamResolver()
        out = {}

        def worker(vid):
            out[vid] = resolver.resolve(vid)

        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"):
            t1 = threading.Thread(target=worker, args=("a",))
            t2 = threading.Thread(target=worker, args=("b",))
            t1.start()
            t2.start()
            t1.join(timeout=3)
            t2.join(timeout=3)

        self.assertEqual(out, {"a": "https://audio/a", "b": "https://audio/b"})
        self.assertEqual(len(instances), 2)
        self.assertFalse(any(inst.overlap_detected for inst in instances))

    def test_warm_prepopulates_pool(self):
        instances = []
        fake_mod = make_fake_yt_dlp(
            factory=lambda opts: FakeYDL(opts, lambda ydl, url: {"url": "https://audio/warm"}, instances),
        )
        resolver = StreamResolver()
        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"):
            resolver.warm()
            self.assertEqual(len(instances), 1)
            self.assertEqual(resolver.resolve("vid1"), "https://audio/warm")
            self.assertEqual(len(instances), 1)  # reused the warmed instance

    def test_requested_formats_fallback(self):
        instances = []
        fake_mod = make_fake_yt_dlp(
            factory=lambda opts: FakeYDL(
                opts,
                lambda ydl, url: {"requested_formats": [{"url": "https://audio/req", "available_at": 0}]},
                instances,
            ),
        )
        resolver = StreamResolver()
        with mock.patch("senada.engine.find_tool", side_effect=self._tools()), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"):
            self.assertEqual(resolver.resolve("vid1"), "https://audio/req")


class VersionPreferenceTests(unittest.TestCase):
    def setUp(self):
        streams._exe_versions.clear()
        streams._prefer_exe_logged.clear()

    def test_prefers_newer_executable_over_older_module(self):
        instances = []
        fake_mod = make_fake_yt_dlp(
            version="2026.10.26",
            factory=lambda opts: FakeYDL(opts, lambda ydl, url: {"url": "https://audio/inproc"}, instances),
        )
        resolver = StreamResolver()
        with mock.patch("senada.engine.find_tool", side_effect=lambda n: "/bin/yt-dlp" if n == "yt-dlp" else None), \
             mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
             mock.patch.object(streams, "_exe_version", return_value="2026.11.23"), \
             mock.patch.object(resolver, "_run", return_value=("https://audio/newer-exe", 0.0)) as mock_run:
            self.assertEqual(resolver.resolve("vid1"), "https://audio/newer-exe")
        mock_run.assert_called_once()
        self.assertEqual(instances, [])

    def test_prefers_inproc_when_module_is_same_or_newer_or_exe_missing(self):
        for mod_ver, exe_ver, exe_path in [
            ("2026.11.23", "2026.11.23", "/bin/yt-dlp"),
            ("2026.11.23", "2026.10.26", "/bin/yt-dlp"),
            ("2026.11.23", "", "/bin/yt-dlp"),
            ("2026.11.23", "", None),
        ]:
            with self.subTest(mod_ver=mod_ver, exe_ver=exe_ver, exe_path=exe_path):
                fake_mod = make_fake_yt_dlp(version=mod_ver)
                with mock.patch.object(streams, "_import_yt_dlp", return_value=fake_mod), \
                     mock.patch.object(streams, "_exe_version", return_value=exe_ver):
                    self.assertIs(streams._choose_inproc(exe_path), fake_mod)

    def test_reads_zipapp_version_without_spawning_subprocess(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = os.path.join(tmp, "yt-dlp")
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("yt_dlp/version.py", "__version__ = '2026.11.23'\n")
            with mock.patch.object(streams.subprocess, "run", side_effect=AssertionError("should not spawn")):
                self.assertEqual(streams._exe_version(zip_path), "2026.11.23")

            # Replacing the archive with a newer version invalidates the cache via mtime/size
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("yt_dlp/version.py", "__version__ = '2026.12.01.1'\n")
            st = os.stat(zip_path)
            os.utime(zip_path, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
            with mock.patch.object(streams.subprocess, "run", side_effect=AssertionError("should not spawn")):
                self.assertEqual(streams._exe_version(zip_path), "2026.12.01.1")


@unittest.skipUnless(sys.platform == "linux", "Linux yt-dlp zipapp support")
class ZipappTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.bin_dir = Path(tmp) / ".local" / "bin"
        self.bin_dir.mkdir(parents=True)
        self.path = self.bin_dir / "yt-dlp"
        self.cache = Path(tmp) / "cache"
        self.enterContext(mock.patch.object(Path, "home", return_value=Path(tmp)))
        self.enterContext(mock.patch.object(streams, "CACHE_DIR", self.cache))

    def isolated_import(self, code):
        # A separate interpreter keeps the real zipimport and sys.modules caches isolated.
        proc = streams.subprocess.run(
            [sys.executable, "-c", "from senada import streams\n"
             "from pathlib import Path\nimport sys\n"
             "sys.path[:] = [p for p in sys.path if not p.endswith(('site-packages', 'dist-packages'))]\n"
             "startup_path = list(sys.path)\n"
             "assert streams._import_yt_dlp() is None\n"
             "path = Path(sys.argv[1])\n" + code,
             str(self.path)], capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_imports_zipapp_after_normal_import_fails(self):
        make_zipapp(self.path)
        self.isolated_import("mod = streams._choose_inproc(str(path))\n"
                             "assert mod is not None\n"
                             "assert mod.version.__version__ == '2026.11.23'\n"
                             "assert sys.path == startup_path\n")

    def test_non_zip_and_native_binary_with_appended_zip_are_not_imported(self):
        self.path.write_bytes(b"#!/bin/sh\nexit 0\n")
        self.isolated_import("assert streams._choose_inproc(str(path)) is None\n")
        make_zipapp(self.path, header=b"\x7fELF")
        self.assertTrue(zipfile.is_zipfile(self.path))
        self.isolated_import("assert streams._choose_inproc(str(path)) is None\n")

    def test_lazy_import_stays_on_original_zipapp_after_replacement(self):
        make_zipapp(self.path)
        make_zipapp(self.bin_dir / "next", version="2026.12.01.1")
        self.isolated_import("assert streams._choose_inproc(str(path)) is not None\n"
                             "path.with_name('next').replace(path)\n"
                             "from yt_dlp.lazy import version\n"
                             "assert version == '2026.11.23'\n"
                             "assert streams._choose_inproc(str(path)) is None\n")

    def test_update_attempts_are_spaced_out_and_persisted_after_failure(self):
        make_zipapp(self.path)
        start = time.time()
        with mock.patch.object(streams.time, "time", return_value=start) as now, \
             mock.patch.object(streams.subprocess, "run", side_effect=OSError) as run:
            streams._update_zipapp(str(self.path))
            now.return_value = start + 86_399
            streams._update_zipapp(str(self.path))
            run.assert_called_once()
            now.return_value = start + 86_401
            streams._update_zipapp(str(self.path))
            self.assertEqual(run.call_count, 2)
        self.assertEqual(streams._exe_version(str(self.path)), "2026.11.23")

    def test_update_runs_on_a_copy_and_installs_a_valid_newer_zipapp(self):
        make_zipapp(self.path)

        def update(cmd, **kwargs):
            self.assertIn("-U", cmd)
            self.assertNotEqual(Path(cmd[0]), self.path)
            self.assertEqual(streams._exe_version(cmd[0]), "2026.11.23")
            make_zipapp(Path(cmd[0]), version="2026.12.01.1")
            self.assertEqual(streams._exe_version(str(self.path)), "2026.11.23")
            return streams.subprocess.CompletedProcess(cmd, 0, "", "")

        with mock.patch.object(streams.subprocess, "run", side_effect=update) as run:
            streams._update_zipapp(str(self.path))
        run.assert_called_once()
        self.assertEqual(streams._exe_version(str(self.path)), "2026.12.01.1")
        self.isolated_import("assert streams._choose_inproc(str(path)).version.__version__ == '2026.12.01.1'\n")

    def test_update_preserves_the_original_when_the_updated_copy_is_invalid(self):
        make_zipapp(self.path)
        original = self.path.read_bytes()

        def update(cmd, **kwargs):
            Path(cmd[0]).write_bytes(b"incomplete download")
            return streams.subprocess.CompletedProcess(cmd, 0, "", "")

        with mock.patch.object(streams.subprocess, "run", side_effect=update):
            streams._update_zipapp(str(self.path))
        self.assertEqual(self.path.read_bytes(), original)

    def test_warm_schedules_update_off_the_caller_thread(self):
        make_zipapp(self.path)
        finished = threading.Event()
        calls = []

        def update(path):
            calls.append((path, threading.current_thread()))
            finished.set()

        with mock.patch("senada.engine.find_tool", return_value=str(self.path)), \
             mock.patch.object(streams, "_choose_inproc", return_value=None), \
             mock.patch.object(streams, "_update_zipapp", side_effect=update):
            StreamResolver().warm()
            self.assertTrue(finished.wait(1))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], str(self.path))
        self.assertIsNot(calls[0][1], threading.current_thread())

    def test_update_skips_other_paths_symlinks_and_non_zipapps(self):
        other = self.bin_dir.parent / "yt-dlp"
        make_zipapp(other)
        self.path.symlink_to(other)
        with mock.patch.object(streams.subprocess, "run") as run:
            streams._update_zipapp(str(other))
            streams._update_zipapp(str(self.path))
            self.path.unlink()
            self.path.write_bytes(b"\x7fELF")
            self.path.chmod(0o755)
            streams._update_zipapp(str(self.path))
        run.assert_not_called()
        self.assertFalse(self.cache.exists())


if __name__ == "__main__":
    unittest.main()
