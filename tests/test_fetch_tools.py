"""Offline tests for packaging/windows/fetch_tools.py: reading the pinned yt-dlp version
and downloading / refreshing yt-dlp.exe from that exact release.
Run: python -m unittest tests/test_fetch_tools.py"""

import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packaging" / "windows"))
try:
    import fetch_tools
finally:
    sys.path.pop(0)


class _FakeResponse:
    def __init__(self, data: bytes):
        self._buf = io.BytesIO(data)

    def read(self, n: int = -1) -> bytes:
        return self._buf.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class PinnedYtdlpVersionTests(unittest.TestCase):
    def test_reads_real_requirements_build_pin(self):
        self.assertEqual(fetch_tools.pinned_ytdlp_version(), "2026.11.23")

    def test_every_build_requirement_is_pinned(self):
        """A library that moves on by itself changes the runtime fingerprint (senada/overlay.py)."""
        lines = fetch_tools.REQUIREMENTS.read_text(encoding="utf-8").splitlines()
        self.assertEqual([line for line in lines if line and not line.startswith("#") and "==" not in line], [])

    def test_parses_with_and_without_extras_and_ignores_other_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            req = Path(tmp) / "requirements-build.txt"
            req.write_text(
                "# yt-dlp==2020.01.01\n"
                "yt-dlp-ejs==0.3.2\n"
                "yt-dlp==2026.05.01  # inline comment\n",
                encoding="utf-8",
            )
            self.assertEqual(fetch_tools.pinned_ytdlp_version(req), "2026.05.01")

            req.write_text(
                "PySide6-Essentials==6.12.0\n"
                "yt-dlp[default,curl-cffi] == 2026.11.23; platform_system == 'Windows'\n",
                encoding="utf-8-sig",
            )
            self.assertEqual(fetch_tools.pinned_ytdlp_version(req), "2026.11.23")

    def test_raises_when_ytdlp_missing_or_unpinned(self):
        with tempfile.TemporaryDirectory() as tmp:
            req = Path(tmp) / "requirements-build.txt"
            req.write_text("yt-dlp>=2026.11.23\nyt-dlp-ejs==0.3.2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                fetch_tools.pinned_ytdlp_version(req)


class FetchYtdlpTests(unittest.TestCase):
    def _mock_urlopen(self, version: str, payload: bytes, sums_override: bytes | None = None):
        digest = hashlib.sha256(payload).hexdigest()
        sums = sums_override if sums_override is not None else f"{digest}  yt-dlp.exe\n".encode()
        base = f"https://github.com/yt-dlp/yt-dlp/releases/download/{version}/"
        requested = []

        def fake_urlopen(req, timeout=60):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            requested.append(url)
            if url == base + "SHA2-256SUMS":
                return _FakeResponse(sums)
            if url == base + "yt-dlp.exe":
                return _FakeResponse(payload)
            raise AssertionError(f"Unexpected URL requested: {url}")

        return fake_urlopen, requested, base

    def test_downloads_pinned_release_and_verifies_checksum(self):
        payload = b"fake-yt-dlp-2026.11.23"
        fake_urlopen, requested, base = self._mock_urlopen("2026.11.23", payload)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                fetch_tools.fetch_ytdlp(out)
            dest = out / "yt-dlp.exe"
            self.assertEqual(dest.read_bytes(), payload)
            self.assertEqual(requested, [base + "SHA2-256SUMS", base + "yt-dlp.exe"])

    def test_skips_download_when_cached_version_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            dest = out / "yt-dlp.exe"
            dest.write_bytes(b"already-pinned")
            with mock.patch.object(fetch_tools, "_ytdlp_version", return_value="2026.11.23"), \
                 mock.patch("urllib.request.urlopen", side_effect=AssertionError("should not download")):
                fetch_tools.fetch_ytdlp(out)
            self.assertEqual(dest.read_bytes(), b"already-pinned")

    def test_redownloads_when_cached_version_differs(self):
        payload = b"fresh-pinned-exe"
        fake_urlopen, requested, base = self._mock_urlopen("2026.11.23", payload)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            dest = out / "yt-dlp.exe"
            dest.write_bytes(b"newer-exe-from-latest")
            with mock.patch.object(fetch_tools, "_ytdlp_version", return_value="2026.12.01"), \
                 mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                fetch_tools.fetch_ytdlp(out)
            self.assertEqual(dest.read_bytes(), payload)
            self.assertEqual(requested, [base + "SHA2-256SUMS", base + "yt-dlp.exe"])

    def test_aborts_and_keeps_existing_file_on_checksum_mismatch(self):
        payload = b"corrupted-download"
        fake_urlopen, _, _ = self._mock_urlopen("2026.11.23", payload, sums_override=b"0" * 64 + b"  yt-dlp.exe\n")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            dest = out / "yt-dlp.exe"
            dest.write_bytes(b"previous-exe")
            with mock.patch.object(fetch_tools, "_ytdlp_version", return_value="2026.10.01"), \
                 mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                with self.assertRaises(SystemExit):
                    fetch_tools.fetch_ytdlp(out)
            self.assertEqual(dest.read_bytes(), b"previous-exe")
            self.assertFalse(dest.with_suffix(".part").exists())

    def test_ytdlp_version_reads_stdout_and_handles_failures(self):
        exe = Path("/tmp/yt-dlp.exe")
        ok = mock.Mock(returncode=0, stdout="2026.11.23\r\n")
        with mock.patch("subprocess.run", return_value=ok) as run:
            self.assertEqual(fetch_tools._ytdlp_version(exe), "2026.11.23")
            self.assertEqual(run.call_args[0][0], [str(exe), "--version"])

        bad = mock.Mock(returncode=1, stdout="2026.11.23\n")
        with mock.patch("subprocess.run", return_value=bad):
            self.assertEqual(fetch_tools._ytdlp_version(exe), "")

        with mock.patch("subprocess.run", side_effect=OSError("exec format error")):
            self.assertEqual(fetch_tools._ytdlp_version(exe), "")


if __name__ == "__main__":
    unittest.main()
