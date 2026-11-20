"""Packs the app update of a release: Senada-App-<version>-<runtime>.zip (see senada/overlay.py).

It holds what an installed Senada with the same runtime fingerprint needs to become this
version: senada/*.py, qml/ and data/senada.png, the same files the spec freezes. Run by
build.ps1 after PyInstaller, which wrote the fingerprint to build/senada-runtime.json.

    python make_app_update.py <repository root> <senada-runtime.json> <output folder>
"""

import json
import sys
import zipfile
from pathlib import Path

DATA_FILES = ["senada.png"]  # the datas in senada.spec, besides qml/


def files(root: Path):
    for path in sorted((root / "senada").glob("*.py")):  # _keys.py too, when the build has it
        yield path, f"senada/{path.name}"
    for path in sorted((root / "qml").rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            yield path, path.relative_to(root).as_posix()
    for name in DATA_FILES:
        yield root / "data" / name, f"data/{name}"


def main(root: Path, runtime_file: Path, out_dir: Path) -> Path:
    info = json.loads(runtime_file.read_text(encoding="utf-8"))
    version, runtime = info["version"], info["runtime"]
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("Senada-App-*.zip"):
        old.unlink()
    archive = out_dir / f"Senada-App-{version}-{runtime}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr("manifest.json", json.dumps({"version": version, "runtime": runtime}))
        for path, name in files(root):
            zf.write(path, name)
    return archive


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    out = main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
    print(f"{out} ({out.stat().st_size // 1024} KB)")
