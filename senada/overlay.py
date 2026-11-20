"""Small "app only" updates for the Windows installer build.

Most releases change only Senada's own code (senada/*.py, qml/, data/), not Python, Qt or the
other libraries frozen into the installer. For those, a release also publishes
Senada-App-<version>-<runtime>.zip (a few MB instead of the full installer). The updater
unpacks it into %LOCALAPPDATA%\\Senada\\app\\<version>\\ and Senada starts from there.

<runtime> is a fingerprint of everything frozen into the build except Senada's own code
(see packaging/windows/senada.spec). An app update only fits an installation with the same
fingerprint; when they differ the updater downloads the full installer instead.

This module runs before the rest of Senada is imported (see run.py), so it uses only the
standard library and nothing else from the senada package.
"""

import compileall
import importlib.machinery
import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

RUNTIME_FILE = "senada-runtime.json"  # next to qml/ in the frozen build
MANIFEST = "manifest.json"  # in each app update
MAX_BOOT_ATTEMPTS = 3  # starts without reaching the window before an app update is given up
APP_ASSET = re.compile(r"Senada-App-(?P<version>\d+(?:\.\d+)*)-(?P<runtime>[0-9a-f]{16})\.zip", re.I)
OVERLAY_DIRS = ("senada", "qml", "data")  # what an app update may contain, besides the manifest


def overlay_root() -> Path:
    base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    return Path(base) / "Senada" / "app"


def version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", version)[:4])


def bundled_root() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))


def bundled_runtime(root: Path | None = None) -> str:
    """The fingerprint of the installed build, "" when unknown (not frozen, or an older build)."""
    try:
        data = json.loads(((root or bundled_root()) / RUNTIME_FILE).read_text(encoding="utf-8"))
        return str(data.get("runtime") or "").lower()
    except (OSError, ValueError, AttributeError):
        return ""


def _read_manifest(folder: Path) -> dict | None:
    try:
        data = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("version") or not data.get("runtime"):
        return None
    if not (folder / "senada" / "__init__.py").is_file() or not (folder / "qml" / "Main.qml").is_file():
        return None
    return data


def _counter(folder: Path, name: str) -> int:
    try:
        return int((folder / name).read_text().strip() or 0)
    except (OSError, ValueError):
        return 0


def choose(root: Path, bundled_version: str, runtime: str) -> Path | None:
    """The newest app update in root that fits this installation; the others are removed."""
    if not root.is_dir():
        return None
    best, best_version = None, version_tuple(bundled_version)
    candidates = []
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        candidates.append(folder)  # everything but the chosen one goes, unpacks cut short too
        manifest = _read_manifest(folder)
        if manifest is None or folder.name.endswith(".tmp") or str(manifest["runtime"]).lower() != runtime:
            continue
        if not (folder / "verified").exists() and _counter(folder, "boots") >= MAX_BOOT_ATTEMPTS:
            continue  # it never got as far as the window: back to the installed version
        version = version_tuple(str(manifest["version"]))
        if version > best_version:
            best, best_version = folder, version
    for folder in candidates:
        if folder != best:
            shutil.rmtree(folder, ignore_errors=True)
    return best


class _OverlayFinder:
    """Imports the senada package from the app update instead of the frozen one."""

    def __init__(self, folder: Path):
        self.folder = str(folder)

    def find_spec(self, name, path=None, target=None):
        if name == "senada":
            return importlib.machinery.PathFinder.find_spec(name, [self.folder])
        if name.startswith("senada."):
            return importlib.machinery.PathFinder.find_spec(name, path)
        return None


def activate() -> Path | None:
    """Called by run.py in the frozen build, before Senada is imported: starts the newest
    fitting app update, if there is one. Never raises: the installed version is the fallback."""
    try:
        from senada import __version__ as bundled_version
        runtime = bundled_runtime()
        if not runtime:
            return None
        folder = choose(overlay_root(), bundled_version, runtime)
        if folder is None:
            return None
        if not (folder / "verified").exists():  # counted until the window has opened once
            (folder / "boots").write_text(str(_counter(folder, "boots") + 1))
        for name in [m for m in sys.modules if m == "senada" or m.startswith("senada.")]:
            del sys.modules[name]
        sys.meta_path.insert(0, _OverlayFinder(folder))
        sys._senada_root = str(folder)  # config.ROOT: qml/ and data/ come from here too
        return folder
    except Exception as e:  # noqa: BLE001 - starting the installed version is always better than not starting
        print(f"App update not used: {e}", file=sys.stderr)
        return None


def mark_started() -> None:
    """The window of an app update has opened: it is kept even if Senada later crashes."""
    folder = getattr(sys, "_senada_root", None)
    if folder:
        try:
            (Path(folder) / "verified").touch()
        except OSError:
            pass


def install(archive: Path, runtime: str, root: Path | None = None) -> Path:
    """Unpacks an app update next to the installed version; Senada uses it from the next start."""
    root = root or overlay_root()
    root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        manifest = json.loads(zf.read(MANIFEST).decode("utf-8"))
        version = str(manifest.get("version") or "")
        if not re.fullmatch(r"\d+(?:\.\d+)*", version):
            raise ValueError(f"the update has no valid version ({version!r})")
        if str(manifest.get("runtime") or "").lower() != runtime:
            raise ValueError("the update does not fit this installation")
        for name in zf.namelist():  # nothing outside the folders an app update has
            parts = Path(name).parts
            if (name.startswith(("/", "\\")) or ".." in parts or ":" in name
                    or (name != MANIFEST and (not parts or parts[0] not in OVERLAY_DIRS))):
                raise ValueError(f"unexpected file in the update: {name}")
        staging = root / f"{version}.tmp"
        shutil.rmtree(staging, ignore_errors=True)
        zf.extractall(staging)
    if _read_manifest(staging) is None:
        shutil.rmtree(staging, ignore_errors=True)
        raise ValueError("the update is incomplete")
    # frozen Senada does not write .pyc files itself; compiled once here, starts stay fast
    compileall.compile_dir(str(staging / "senada"), quiet=1, workers=1)
    target = root / version
    shutil.rmtree(target, ignore_errors=True)
    staging.rename(target)
    return target
