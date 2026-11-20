import importlib.util
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from senada import overlay

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = "0123456789abcdef"


def make_update(folder: Path, version: str, runtime: str = RUNTIME, extra: dict | None = None) -> Path:
    archive = folder / f"Senada-App-{version}-{runtime}.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("manifest.json", json.dumps({"version": version, "runtime": runtime}))
        zf.writestr("senada/__init__.py", f'__version__ = "{version}"\n')
        zf.writestr("senada/hello.py", "WHO = 'update'\n")
        zf.writestr("qml/Main.qml", "import QtQuick\nItem {}\n")
        for name, text in (extra or {}).items():
            zf.writestr(name, text)
    return archive


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.root = self.dir / "app"

    def tearDown(self):
        self.tmp.cleanup()

    def test_install_unpacks_and_compiles(self):
        target = overlay.install(make_update(self.dir, "1.0.13"), RUNTIME, self.root)
        self.assertEqual(target, self.root / "1.0.13")
        self.assertTrue((target / "qml" / "Main.qml").is_file())
        self.assertTrue(list((target / "senada" / "__pycache__").glob("hello.*.pyc")))
        self.assertFalse((self.root / "1.0.13.tmp").exists())

    def test_install_refuses_another_runtime(self):
        with self.assertRaises(ValueError):
            overlay.install(make_update(self.dir, "1.0.13", runtime="ffffffffffffffff"), RUNTIME, self.root)
        self.assertFalse((self.root / "1.0.13").exists())

    def test_install_refuses_files_outside_its_folders(self):
        for name in ("../evil.py", "Senada.exe", "/abs.py", "senada/../../x.py"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                overlay.install(make_update(self.dir, "1.0.13", extra={name: "x"}), RUNTIME, self.root)

    def test_install_refuses_an_incomplete_update(self):
        archive = self.dir / "broken.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("manifest.json", json.dumps({"version": "1.0.13", "runtime": RUNTIME}))
            zf.writestr("senada/__init__.py", "")
        with self.assertRaises(ValueError):
            overlay.install(archive, RUNTIME, self.root)
        self.assertEqual(list(self.root.iterdir()), [])


class ChooseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.root = self.dir / "app"

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, version, runtime=RUNTIME):
        return overlay.install(make_update(self.dir, version, runtime), runtime, self.root)

    def test_newest_fitting_update_wins_and_the_rest_goes(self):
        self.add("1.0.13")
        newest = self.add("1.0.14")
        self.add("1.0.15", runtime="ffffffffffffffff")  # made for another installer build
        self.assertEqual(overlay.choose(self.root, "1.0.12", RUNTIME), newest)
        self.assertEqual([p.name for p in self.root.iterdir()], ["1.0.14"])

    def test_not_newer_than_the_installed_version(self):
        self.add("1.0.13")
        self.assertIsNone(overlay.choose(self.root, "1.0.13", RUNTIME))  # the installer brought it
        self.assertEqual(list(self.root.iterdir()), [])

    def test_given_up_after_failed_starts(self):
        folder = self.add("1.0.13")
        (folder / "boots").write_text(str(overlay.MAX_BOOT_ATTEMPTS))
        self.assertIsNone(overlay.choose(self.root, "1.0.12", RUNTIME))

    def test_kept_after_failed_starts_once_it_has_started(self):
        folder = self.add("1.0.13")
        (folder / "boots").write_text(str(overlay.MAX_BOOT_ATTEMPTS))
        (folder / "verified").touch()
        self.assertEqual(overlay.choose(self.root, "1.0.12", RUNTIME), folder)

    def test_no_folder(self):
        self.assertIsNone(overlay.choose(self.root, "1.0.12", RUNTIME))


class FinderTest(unittest.TestCase):
    def test_senada_modules_come_from_the_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = overlay.install(make_update(Path(tmp), "9.9.9"), RUNTIME, Path(tmp) / "app")
            finder = overlay._OverlayFinder(folder)
            spec = finder.find_spec("senada")
            self.assertEqual(Path(spec.origin), folder / "senada" / "__init__.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertEqual(module.__version__, "9.9.9")
            sub = finder.find_spec("senada.hello", module.__path__)
            self.assertEqual(Path(sub.origin), folder / "senada" / "hello.py")
            self.assertIsNone(finder.find_spec("json"))


class BundledRuntimeTest(unittest.TestCase):
    def test_read_from_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(overlay.bundled_runtime(Path(tmp)), "")  # older build: no file
            (Path(tmp) / overlay.RUNTIME_FILE).write_text(json.dumps({"runtime": "ABCDEF0123456789"}))
            self.assertEqual(overlay.bundled_runtime(Path(tmp)), "abcdef0123456789")


class MakeAppUpdateTest(unittest.TestCase):
    def test_release_package_installs(self):
        sys.path.insert(0, str(ROOT / "packaging" / "windows"))
        try:
            import make_app_update
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runtime_file = tmp / "senada-runtime.json"
            runtime_file.write_text(json.dumps({"version": "1.2.3", "runtime": RUNTIME}))
            archive = make_app_update.main(ROOT, runtime_file, tmp / "dist")
            self.assertEqual(archive.name, f"Senada-App-1.2.3-{RUNTIME}.zip")
            self.assertTrue(overlay.APP_ASSET.fullmatch(archive.name))
            target = overlay.install(archive, RUNTIME, tmp / "app")
            self.assertTrue((target / "senada" / "main.py").is_file())
            self.assertTrue((target / "senada" / "overlay.py").is_file())
            self.assertTrue((target / "data" / "senada.png").is_file())


if __name__ == "__main__":
    unittest.main()
