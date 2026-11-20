import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    from PySide6.QtCore import QCoreApplication

    from senada import updater
    from senada.updater import Updater, pick_app_asset, pick_setup_asset, version_tuple
except ImportError:  # PySide6 not installed
    version_tuple = None

RUNTIME = "0123456789abcdef"


@unittest.skipIf(version_tuple is None, "PySide6 tidak terpasang")
class ReleaseVersionTest(unittest.TestCase):
    def test_version_tuple(self):
        self.assertEqual(version_tuple("v1.2.10"), (1, 2, 10))
        self.assertEqual(version_tuple("1.0.0"), (1, 0, 0))
        self.assertEqual(version_tuple("Senada v2"), (2,))

    def test_newer_versions_compare_numerically(self):
        self.assertGreater(version_tuple("v1.10.0"), version_tuple("1.9.9"))
        self.assertGreater(version_tuple("v1.0.1"), version_tuple("1.0.0"))
        self.assertFalse(version_tuple("v1.0.0") > version_tuple("1.0.0"))

    def test_pick_setup_asset(self):
        assets = [{"name": "Source code.zip"}, {"name": "Senada-Setup-1.2.0.exe"}, {"name": "notes.txt"}]
        self.assertEqual(pick_setup_asset(assets)["name"], "Senada-Setup-1.2.0.exe")
        self.assertIsNone(pick_setup_asset([{"name": "Senada-Setup-1.2.0.exe.sig"}]))
        self.assertIsNone(pick_setup_asset([]))

    def test_pick_app_asset_only_for_the_same_runtime(self):
        rt = "0123456789abcdef"
        assets = [{"name": "Senada-Setup-1.2.0.exe"}, {"name": f"Senada-App-1.2.0-{rt}.zip"}]
        self.assertEqual(pick_app_asset(assets, "v1.2.0", rt)["name"], f"Senada-App-1.2.0-{rt}.zip")
        self.assertIsNone(pick_app_asset(assets, "v1.2.0", "ffffffffffffffff"))  # other Python/Qt
        self.assertIsNone(pick_app_asset(assets, "v1.2.1", rt))  # left over from another version
        self.assertIsNone(pick_app_asset(assets, "v1.2.0", ""))  # older build: runtime unknown



class SyncWorker:
    def run(self, job, on_ok, on_err):
        try:
            result = job()
        except Exception as e:  # noqa: BLE001
            on_err(e)
        else:
            on_ok(result)


@unittest.skipIf(version_tuple is None, "PySide6 tidak terpasang")
class ApplyReleaseTest(unittest.TestCase):
    """The installer build updates with the small app update when it fits, else the installer."""

    def setUp(self):
        from tests.test_overlay import make_update
        self.app = QCoreApplication.instance() or QCoreApplication([])
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.zip = make_update(self.dir, "1.2.0", RUNTIME)
        self.setup_exe = self.dir / "Senada-Setup-1.2.0.exe"
        self.setup_exe.write_bytes(b"MZ")
        for patcher in (mock.patch.object(updater, "UPDATES_DIR", self.dir / "updates"),
                        mock.patch.dict(os.environ, {"LOCALAPPDATA": str(self.dir)})):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.u = Updater(SyncWorker(), release_mode=True)  # its own timers never fire: no event loop
        self.u._runtime = RUNTIME
        self.launched, self.events = [], []
        self.u.launch_installer = self.launched.append
        self.u.restartRequested.connect(lambda: self.events.append("restart"))
        self.u.quitRequested.connect(lambda: self.events.append("quit"))

    def tearDown(self):
        self.tmp.cleanup()

    def release(self, app=True):
        self.u._release = {"tag": "v1.2.0", "asset": {"name": self.setup_exe.name},
                           "app": {"name": self.zip.name} if app else None}

    def apply(self):
        with mock.patch.object(updater.QTimer, "singleShot", lambda ms, fn: fn()):
            self.u.applyUpdate()

    def fake_download(self, fail_app=False):
        def download(asset, progress=None):
            if asset["name"].endswith(".zip"):
                if fail_app:
                    raise RuntimeError("checksum")
                return self.zip
            return self.setup_exe
        return mock.patch.object(updater, "_download", download)

    def test_app_update_installs_and_restarts(self):
        self.release()
        with self.fake_download():
            self.apply()
        self.assertTrue((self.dir / "Senada" / "app" / "1.2.0" / "qml" / "Main.qml").is_file())
        self.assertEqual(self.events, ["restart"])
        self.assertEqual(self.launched, [])

    def test_falls_back_to_the_installer(self):
        self.release()
        with self.fake_download(fail_app=True):
            self.apply()
        self.assertEqual(self.launched, [self.setup_exe])
        self.assertEqual(self.events, ["quit"])

    def test_installer_when_there_is_no_fitting_app_update(self):
        self.release(app=False)
        with self.fake_download():
            self.apply()
        self.assertEqual(self.launched, [self.setup_exe])
        self.assertFalse((self.dir / "Senada" / "app").exists())


if __name__ == "__main__":
    unittest.main()
