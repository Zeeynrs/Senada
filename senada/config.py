"""Paths and persisted settings for Senada."""

import json
import os
import subprocess
import sys
from pathlib import Path

APP_ID = "senada"
IS_WINDOWS = sys.platform == "win32"
FROZEN = getattr(sys, "frozen", False)  # running from the PyInstaller build (Windows installer)
if FROZEN:
    # qml/, data/: from an app update when one is running (see overlay.py), else from the build
    ROOT = Path(getattr(sys, "_senada_root", None) or getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    APP_DIR = Path(sys.executable).resolve().parent  # folder holding Senada.exe
else:
    ROOT = Path(__file__).resolve().parent.parent
    APP_DIR = ROOT
BIN_DIR = APP_DIR / "bin"  # optional bundled tools (mpv, yt-dlp), mainly for Windows

if IS_WINDOWS:
    # %APPDATA%\Senada for settings and the library, %LOCALAPPDATA%\Senada\Cache for caches
    CONFIG_DIR = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "Senada"
    CACHE_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "Senada" / "Cache"
else:
    CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP_ID
    CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / APP_ID

# child processes (mpv, yt-dlp, git) must not flash a console window on Windows
NO_WINDOW = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0
SETTINGS_FILE = CONFIG_DIR / "settings.json"
LIBRARY_FILE = CONFIG_DIR / "library.json"
PLAYBACK_FILE = CONFIG_DIR / "playback.json"
AUDIO_CACHE = CACHE_DIR / "audio"
# songs downloaded to play without internet: in the user's Music folder, easy to find and back up
DOWNLOADS_DIR = Path(os.environ.get("SENADA_DOWNLOADS") or Path.home() / "Music" / "Senada")
DOWNLOADS_FILE = CONFIG_DIR / "downloads.json"
# senada.log and mpv.log: what happened, for when something does not work (%LOCALAPPDATA%\Senada\logs)
LOG_DIR = CACHE_DIR.parent / "logs" if IS_WINDOWS else CACHE_DIR / "logs"

# The Discord application whose name shows as "Listening to …" (discord.com/developers);
# SENADA_DISCORD_APP_ID overrides it. Empty: no Rich Presence.
DISCORD_APP_ID = (os.environ.get("SENADA_DISCORD_APP_ID") or "1570939212226629734").strip()

# Senada's Last.fm API account, for scrobbling (scrobble.py). Not in git: the Windows build
# writes senada/_keys.py from the repository's secrets (packaging/windows/build.ps1), and
# SENADA_LASTFM_API_KEY / _SECRET in the environment take precedence. Without them Last.fm is
# off and Libre.fm still works.
def _build_key(name: str) -> str:
    try:
        from . import _keys
    except ImportError:
        return ""
    return str(getattr(_keys, name, "") or "")


LASTFM_API_KEY = (os.environ.get("SENADA_LASTFM_API_KEY") or _build_key("LASTFM_API_KEY")).strip()
LASTFM_API_SECRET = (os.environ.get("SENADA_LASTFM_API_SECRET") or _build_key("LASTFM_API_SECRET")).strip()
# never written to a backup file (see Settings.snapshot)
PRIVATE_SETTINGS = ("scrobble_session", "remote_key", "remote_guest_key")

# mini player styles (qml/MiniPlayer.qml); the first is the default
ISLAND_STYLES = ("classic", "wave", "notch")

AUDIO_FORMATS = {
    "best": "bestaudio[ext=m4a]/bestaudio/best",
    "auto": "bestaudio[ext=m4a]/bestaudio/best",
    "high": "bestaudio[abr<=160]/bestaudio/best",
    "medium": "bestaudio[abr<=128]/bestaudio/best",
}


def format_for_quality(quality: str) -> str:
    return AUDIO_FORMATS.get(str(quality or "best").lower(), AUDIO_FORMATS["best"])


def normalize_island_style(style: str) -> str:
    return style if style in ISLAND_STYLES else ISLAND_STYLES[0]


DEFAULTS = {
    "language": "en",  # "en" or "id" (see i18n.py)
    "display_name": "",
    "theme": "system",  # "system", "dark", "light"
    "accent": "default",  # accent colour key, see Theme.accents in qml/Theme.qml
    "accent_strength": "vivid",  # "subtle" or "vivid" (adds a glow of the accent at the top of pages)
    "glass": "off",  # "off", "cover", "desktop"; legacy "liquid" is disabled during redevelopment
    "glass_opacity": 0.62,  # how opaque the glass panels are (0.3 - 0.9)
    "device_name": "Senada",
    "visualizer": True,
    "visualizer_style": "bars",
    "immersive_style": "visualizer",  # full view: "visualizer", "vinyl", "poster", "orbit", "desk" (see session.py)
    "desk_glow": True,  # the Desktop full view: a glowing frame with sparks around the window
    "desk_background": "cover",  # behind the Desktop full view: "cover" or "video" (see videos.py)
    "desk_queue_pos": [],  # where the Desktop full view's queue was dragged: [x, y] as shares of the room, [] = its own place
    "desk_lyrics_pos": [],  # the same for its lyrics / equalizer panel ([] = the side the queue is not on)
    "orbit_queue_pos": [],
    "orbit_lyrics_pos": [],
    "seek_style": "line",  # seek bars: "line", "wave", "bars", "dots" (see qml/SeekTrack.qml)
    "mini_player": True,  # small player at the top of the screen while the window is minimized
    "island_style": ISLAND_STYLES[0],
    "player_bar": "docked",  # "docked" along the bottom, or "floating" (a rounded card above it)
    "island_dock": 10,  # seconds before it tucks into the top edge of the screen (5 - 15), 0: never
    "audio_quality": "best",  # 'best', 'high', 'medium'
    "audio_device": "auto",  # mpv audio-device name ("auto" = system default)
    "autoplay": False,  # queue similar tracks automatically when the queue ends
    "cache_audio": True,
    "lyrics_source": "auto",  # "auto", "lrclib", "ytmusic", "netease" (see lyrics.py)
    # how lyrics look (see session.py LYRICS_LOOK): size, font, alignment, how the sung line stands out
    "lyrics_size": "medium",
    "lyrics_font": "sans",
    "lyrics_align": "left",
    "lyrics_highlight": "bright",
    "lyrics_word": "wipe",  # karaoke: the sung words "wipe", "rise" or "pop"
    "lyrics_motion": "slide",  # the list moving on to the next line: "slide", "spring" or "none"
    "lyrics_depth": False,  # lines away from the sung one a little blurred
    "lyrics_interlude": True,  # dots in an instrumental break
    "lyrics_extra": "off",  # under each line: "off", "roman" (romanization) or "trans" (translation)
    "lyrics_translate_online": False,  # translate with Google Translate (sends it the lyrics' text)
    "effects": {},  # equalizer and tempo (see effects.py)
    "discord_presence": False,  # show the song on the user's Discord profile (see discord.py)
    "discord_show_paused": False,  # keep showing it while paused
    "tray": False,  # an icon in the system tray (next to the clock) with play / pause and quit
    "scrobble_service": "",  # "lastfm" or "librefm" once connected (see scrobble.py)
    "scrobble_user": "",
    "scrobble_session": "",  # the service's session key; kept out of backups
    "remote": False,  # the phone remote (see remote.py)
    "remote_key": "",  # the random key in its link; kept out of backups
    "remote_party": False,  # listen together: friends add songs with the guest link (see remote.py)
    "remote_guest_key": "",  # the random key in the guest link; kept out of backups
    "local_folders": [],  # folders of music files on this computer (see localfiles.py)
    "window_maximized": True,  # Senada opens maximized (it remembers how the window was left)
    "close_to_tray": True,  # with the tray icon, closing the window leaves Senada playing there
    "tray_hint_shown": False,  # the one-time "still playing in the tray" message was shown
}


def write_private(path: Path, data: dict) -> None:
    """Write JSON readable only by the current user."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


class Settings:
    def __init__(self):
        saved = read_json(SETTINGS_FILE)
        saved.pop("client_id", None)  # left over from the Spotify login era
        self._data = {**DEFAULTS, **saved}
        self._data["island_style"] = normalize_island_style(self._data["island_style"])

    def __getitem__(self, key):
        return self._data.get(key, DEFAULTS.get(key))

    def get(self, key, default=None):
        return self._data.get(key, DEFAULTS.get(key, default))

    def snapshot(self) -> dict:
        """The settings as saved (for a backup)."""
        return {k: v for k, v in json.loads(json.dumps(self._data)).items() if k not in PRIVATE_SETTINGS}

    def restore(self, data: dict):
        """Take the settings of a backup; the app reads most of them at start, so it restarts after."""
        self._data = {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS}}
        self._data["island_style"] = normalize_island_style(self._data["island_style"])
        write_private(SETTINGS_FILE, self._data)

    def __setitem__(self, key, value):
        if self._data.get(key) != value:
            self._data[key] = value
            write_private(SETTINGS_FILE, self._data)
