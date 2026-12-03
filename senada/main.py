import os
import signal
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
from PySide6.QtQuickControls2 import QQuickStyle

from . import logs
from .catalog import Catalog
from .config import BIN_DIR, FROZEN, IS_WINDOWS, ROOT, Settings
from .resolver import AudioResolver
from .library import Library
from .downloads import Downloads
from .discord import DiscordPresence
from .backup import Backup
from .crossfade import CrossfadeEngine
from .dailymix import DailyMixes
from .localfiles import LocalFiles
from .plays import PlayTracker
from .remote import Remote
from .scrobble import Scrobbler
from .stats import Stats
from .effects import AudioEffects
from .imagecache import ImageCache
from .instance import Instance, ask_running_to_show
from .lyric_search import LyricSearch
from .lyrics import Lyrics
from .player import Player
from .session import Session
from .store import LocalStore
from .updater import Updater
from .videos import MusicVideos
from .visualizer import Visualizer
from .worker import Async


def _ensure_user_bins_in_path():
    """Put bundled tools (bin/) and ~/.local/bin on PATH, also when started from a shortcut."""
    path_parts = os.environ.get("PATH", "").split(os.pathsep) if os.environ.get("PATH") else []
    for extra in (Path.home() / ".local" / "bin", BIN_DIR):
        s = str(extra)
        if extra.is_dir() and s not in path_parts:
            path_parts.insert(0, s)
    os.environ["PATH"] = os.pathsep.join(path_parts)


def main():
    logs.setup()
    _ensure_user_bins_in_path()
    if not IS_WINDOWS and os.environ.get("WAYLAND_DISPLAY"):
        os.environ.setdefault("QT_QPA_PLATFORM", "wayland;xcb")
    if IS_WINDOWS:
        try:  # own taskbar group and icon instead of python.exe's
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Senada.MusicPlayer")
        except (AttributeError, OSError):
            pass
    # windows get an alpha channel so the "Transparan" glass mode can show the desktop through
    QQuickWindow.setDefaultAlphaBuffer(True)
    if IS_WINDOWS:
        # Qt's default Direct3D renderer does not hand that alpha to the Windows compositor, so
        # "Transparan" showed a flat grey/black sheet; OpenGL does (QSG_RHI_BACKEND still overrides)
        QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Senada")
    app.setOrganizationName("senada")
    app.setDesktopFileName("senada")  # Wayland app_id, for Hyprland window rules
    app.setWindowIcon(QIcon(str(ROOT / "data" / "senada.png")))
    app.setFont(QFont(["Google Sans Flex", "Google Sans", "Segoe UI Variable Text", "Segoe UI",
                       "Noto Sans", "sans-serif"], 10))
    QQuickStyle.setStyle("Basic")
    # one Senada at a time: a second start brings the running one forward (it may be in the tray)
    if ask_running_to_show():
        sys.exit(0)
    instance = Instance()
    # Ctrl+C, and the system asking Senada to close (logout, `kill`, closed terminal):
    # quit the normal way so mpv and the visualizer are stopped too
    # (through session.quit, so closing the window does not just send it to the tray)
    for sig in ("SIGINT", "SIGTERM", "SIGHUP"):
        if hasattr(signal, sig) and not (IS_WINDOWS and sig != "SIGINT"):
            signal.signal(getattr(signal, sig), lambda *_: session.quit())
    keepalive = QTimer()  # lets Python handle Ctrl+C while Qt's loop runs
    keepalive.timeout.connect(lambda: None)
    keepalive.start(500)

    settings = Settings()
    worker = Async()
    store = LocalStore()
    catalog = Catalog(store)
    session = Session(settings, worker)
    instance.showRequested.connect(session.showRequested)
    audio_engine = CrossfadeEngine()  # mpv (and a second one only while crossfade is on)
    resolver = AudioResolver()
    downloads = Downloads(resolver)
    catalog.downloads = downloads
    music_videos = MusicVideos(worker)  # behind the Desktop and Orbit full views
    player = Player(worker, audio_engine, resolver, settings, store, catalog, downloads, music_videos=music_videos)
    localfiles = LocalFiles(settings)       # music folders on this computer
    catalog.localfiles = player.localfiles = localfiles
    localfiles.toast.connect(session.toast)
    library = Library(store, catalog, worker, session, player, resolver)
    library.toast.connect(session.toast)
    downloads.toast.connect(session.toast)

    def on_language():  # text made in Python follows too: pages, Home shelves, update status
        catalog.clear()
        library.refreshAll()
        updater.changed.emit()
        lyrics.refreshExtra()

    session.languageChanged.connect(on_language)

    def on_cache_cleared():  # Settings → Clear cache: these lookups are redone too
        catalog.clear()
        lyrics.clear_cache()
        music_videos.clear_cache()
    session.changed.connect(player.applyAudioSettings)
    lyrics = Lyrics(player, worker, settings, downloads)
    lyrics.localfiles = localfiles
    lyric_search = LyricSearch(worker, player, resolver, downloads, localfiles, lyrics, store)  # Search → Lyrics
    lyric_search.toast.connect(session.toast)
    effects = AudioEffects(settings, audio_engine)
    discord = DiscordPresence(player, settings, effects)
    visualizer = Visualizer()
    updater = Updater(worker)
    updater.toast.connect(session.toast)
    restarting = False

    def request_restart():
        nonlocal restarting
        restarting = True
        session.quit()

    updater.restartRequested.connect(request_restart)
    plays = PlayTracker(player)          # what is heard, and for how long
    stats = Stats(plays, player)         # Your stats
    daily_mixes = DailyMixes(worker, store, stats.log)  # Home's Daily Mixes, made once a day
    catalog.dailymixes = library.dailymixes = daily_mixes
    scrobbler = Scrobbler(plays, settings, worker)  # Last.fm / Libre.fm
    scrobbler.toast.connect(session.toast)
    remote = Remote(player, settings, lyrics)    # the phone remote (off until switched on)
    remote.toast.connect(session.toast)
    backup = Backup(store, settings)
    images = ImageCache()  # cover art kept on disk between starts
    images.toast.connect(session.toast)
    images.cleared.connect(on_cache_cleared)
    backup.toast.connect(session.toast)
    backup.restored.connect(library.reload)
    backup.restored.connect(player.reload_parts)  # favorite parts come with the library
    backup.restartRequested.connect(request_restart)  # restored settings apply from the next start
    updater.quitRequested.connect(session.quit)
    media_controls = None
    wake_filter = None

    def on_quit():
        if wake_filter is not None:
            app.removeNativeEventFilter(wake_filter)
        player.save_playback_state()
        plays.flush()  # the song playing now counts too
        stats.close()
        daily_mixes.close()
        remote.close()
        images.close()
        audio_engine.quit()
        visualizer.stop()
        player.stop()
        worker.shutdown()
        if media_controls is not None:
            media_controls.close()
        instance.close()  # before a restart starts the new Senada, which would find this one

    app.aboutToQuit.connect(on_quit)

    engine = QQmlApplicationEngine()
    engine.warnings.connect(lambda ws: [print("QML:", w.toString(), file=sys.stderr) for w in ws])
    ctx = engine.rootContext()
    for name, obj in (("session", session), ("player", player), ("library", library),
                      ("lyrics", lyrics), ("visualizer", visualizer), ("downloads", downloads), ("effects", effects), ("discord", discord),
                      ("updater", updater), ("backup", backup), ("stats", stats), ("scrobbler", scrobbler),
                      ("localfiles", localfiles), ("remote", remote), ("images", images)):
        ctx.setContextProperty(name, obj)
    ctx.setContextProperty("lyricSearch", lyric_search)
    ctx.setContextProperty("videos", music_videos)
    ctx.setContextProperty("dailyMixes", daily_mixes)
    engine.load(str(ROOT / "qml" / "Main.qml"))
    if not engine.rootObjects():
        sys.exit("Senada: the interface could not be loaded (see the QML messages above)")

    window = engine.rootObjects()[0]
    session.set_window(window)
    if FROZEN:
        from . import overlay
        overlay.mark_started()  # an app update that gets this far is kept
    try:
        from .mpris import Mpris
        mpris = Mpris(player, session.showRequested.emit, session.quit)
    except Exception as e:  # MPRIS is optional: no dbus-python or no session bus
        print(f"MPRIS is off: {e}", file=sys.stderr)
        mpris = None
    if IS_WINDOWS:
        from .power import WindowsWakeFilter

        wake_filter = WindowsWakeFilter(player.on_system_resume)
        app.installNativeEventFilter(wake_filter)
        try:
            from .smtc import MediaControls
            media_controls = MediaControls(player)
        except Exception as e:  # optional too: the winrt packages are missing, or Windows says no
            print(f"Windows media controls are off: {e}", file=sys.stderr)

    player.start()
    player.restore_playback_state()
    library.refreshAll()
    backup.weekly()
    if localfiles.folders:
        localfiles.rescan()  # songs added or removed while Senada was closed

    ret = app.exec()
    # the interface goes first: torn down after the objects it shows (lyrics, player, …),
    # its bindings would read them as null and fill the log with errors
    session._window = None
    del window, ctx
    del engine
    if restarting:
        if FROZEN:  # Senada.exe restarts itself
            args = [sys.executable, *sys.argv[1:]]
        else:
            args = [sys.executable, str(ROOT / "run.py"), *sys.argv[1:]]
        if IS_WINDOWS:  # execv on Windows spawns a child and returns, so start it detached and exit
            import subprocess
            subprocess.Popen(args, close_fds=True)
            sys.exit(0)
        os.execv(sys.executable, args)
    sys.exit(ret)
