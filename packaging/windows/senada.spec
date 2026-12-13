# PyInstaller spec for the Windows build of Senada. Run through build.ps1, which first
# creates build\senada.ico; the result is dist\Senada\Senada.exe (+ _internal\).
import json
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
                                                 StringTable, VarFileInfo, VarStruct,
                                                 VSVersionInfo)

HERE = Path(SPECPATH)
ROOT = HERE.parent.parent
VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "senada" / "__init__.py").read_text()).group(1)
nums = tuple(int(n) for n in re.findall(r"\d+", VERSION)[:4]) + (0,) * 4
nums = nums[:4]

version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=nums, prodvers=nums),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("CompanyName", "Zeeynrs"),
            StringStruct("FileDescription", "Senada Music Player"),
            StringStruct("FileVersion", VERSION),
            StringStruct("InternalName", "Senada"),
            StringStruct("LegalCopyright", "GPL-3.0"),
            StringStruct("OriginalFilename", "Senada.exe"),
            StringStruct("ProductName", "Senada"),
            StringStruct("ProductVersion", VERSION),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
    ],
)

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT)],
    datas=[
        (str(ROOT / "qml"), "qml"),
        (str(ROOT / "data" / "senada.png"), "data"),
    ] + collect_data_files("yt_dlp", includes=["**/*.js"]) + collect_data_files("yt_dlp_ejs", includes=["**/*.js"]),
    hiddenimports=(
        collect_submodules("senada")
        + collect_submodules("yt_dlp", filter=lambda name: not name.startswith("yt_dlp.__pyinstaller"))
        + ["PySide6.QtMultimedia"]
    ),
    # dbus/MPRIS is Linux-only; the rest is never used and only adds size
    excludes=["dbus", "tkinter", "unittest", "pydoc", "PySide6.QtWidgets", "PySide6.QtMultimediaWidgets"],
    noarchive=False,
)


def ours(source: str) -> bool:
    """Only DLLs that come with Python and the packages in requirements-build.txt. PyInstaller also
    looks through PATH, and on GitHub's build machine it took Windows' own api-ms-win-*.dll and
    ucrtbase.dll from a Java there, and OpenSSL from a MySQL: other files whenever those are
    updated. Windows 10 and 11 have the first; without OpenSSL, Qt uses Windows' own TLS."""
    path = Path(source).resolve()
    return any(path.is_relative_to(Path(p).resolve()) for p in (sys.prefix, sys.base_prefix))


for name, source, _ in a.binaries:
    if not ours(source):
        print(f"Left out, not from Python or its packages: {name} ({source})")
a.binaries = [b for b in a.binaries if ours(b[1])]


def runtime_fingerprint() -> str:
    """What app updates must match (see senada/overlay.py): everything frozen into the build
    except Senada's own code, qml/ and data/, which an app update brings itself."""
    import hashlib

    import PyInstaller

    def file_hash(path):
        h = hashlib.sha256()
        try:
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
        except (OSError, TypeError):
            return "-"
        return h.hexdigest()

    lines = [f"python {sys.version}", f"pyinstaller {PyInstaller.__version__}"]
    for name, src, kind in list(a.scripts) + list(a.pure) + list(a.binaries) + list(a.datas):
        dest = name.replace("\\", "/")
        if kind == "PYMODULE" and (dest == "senada" or dest.startswith("senada.")):
            continue
        if kind == "DATA" and (dest.startswith("qml/") or dest.startswith("data/")):
            continue
        if dest == "base_library.zip":  # rebuilt with new timestamps each time; Python's version covers it
            continue
        # pip's list of a package's files, with the hash of the .exe it makes for the package's
        # command (websockets.exe), which has the time it was made in it
        if dest.endswith(".dist-info/RECORD"):
            continue
        lines.append(f"{kind} {name} {file_hash(src)}")
    lines.sort()
    # what went into it, to compare two builds when their fingerprints differ
    (HERE / "build" / "senada-runtime-inputs.txt").write_text("\n".join(lines))
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16]


RUNTIME = runtime_fingerprint()
runtime_file = HERE / "build" / "senada-runtime.json"
runtime_file.parent.mkdir(parents=True, exist_ok=True)
runtime_file.write_text(json.dumps({"version": VERSION, "runtime": RUNTIME}))
a.datas += [("senada-runtime.json", str(runtime_file), "DATA")]
print(f"Senada {VERSION}: runtime {RUNTIME}")

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Senada",
    icon=str(HERE / "build" / "senada.ico"),
    version=version_info,
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Senada", upx=False)
