"""The mini player moves in one smooth motion between floating, tucked into the top edge and
opened, and the notch style stays tucked and opens in place (qml/MiniPlayer.qml)."""

import os
import subprocess
import sys
import unittest

try:
    import PySide6  # noqa: F401
except ImportError:  # PySide6 not installed
    PySide6 = None

SCRIPT = r'''
import sys
from pathlib import Path
from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

class Player(QObject):
    stateChanged = Signal(); positionChanged = Signal(); queueChanged = Signal(); trackChanged = Signal()
    @Property("QVariantMap", notify=stateChanged)
    def state(self): return {"hasTrack": True, "isPlaying": True, "name": "Song", "artists": "Artist",
                             "durationMs": 200000, "uri": "x"}
    @Property(int, notify=positionChanged)
    def position(self): return 61000
    @Property("QVariantList", notify=queueChanged)
    def queue(self): return []
    @Slot()
    def togglePlay(self): pass
    @Slot()
    def next(self): pass
    @Slot()
    def previous(self): pass
    @Slot(int)
    def seek(self, ms): pass

class Lyrics(QObject):
    changed = Signal()
    @Property("QVariantList", notify=changed)
    def lines(self): return [{"t": 60000, "text": "a sung line"}, {"t": 64000, "text": "the next one"}]
    @Property(bool, notify=changed)
    def synced(self): return True
    @Property(int, notify=changed)
    def current(self): return 0
    @Property(str, notify=changed)
    def status(self): return "ready"
    @Property(str, notify=changed)
    def source(self): return "auto"
    @Property(int, notify=changed)
    def offset(self): return 0
    @Property(int, notify=changed)
    def position(self): return 61000
    @Slot(int)
    def adjustOffset(self, d): pass
    @Slot()
    def resetOffset(self): pass

class Session(QObject):
    changed = Signal()
    style = "classic"
    def _get(self): return self.style
    def _set(self, v): self.style = v; self.changed.emit()
    islandStyle = Property(str, _get, _set, notify=changed)
    @Property(int, notify=changed)
    def islandDock(self): return 10
    @Property(str, notify=changed)
    def seekStyle(self): return "line"
    @Property(str, notify=changed)
    def themeMode(self): return "dark"
    area = None
    @Slot(QObject, int, int, int, int)
    def setInputArea(self, window, x, y, w, h): self.area = (x, y, w, h)
    @Slot()
    def prepareMiniPlayer(self): pass

QQuickStyle.setStyle("Basic")
app = QGuiApplication([])
qml = Path(sys.argv[1])
player, lyrics, session = Player(), Lyrics(), Session()
engine = QQmlEngine()
for name, obj in (("player", player), ("lyrics", lyrics), ("session", session), ("visualizer", None)):
    engine.rootContext().setContextProperty(name, obj)
comp = QQmlComponent(engine, QUrl.fromLocalFile(str(qml / "MiniPlayer.qml")))
island = comp.create()
assert island is not None, "\n".join(e.toString() for e in comp.errors())
island.show()

def find(name): return island.findChild(QObject, name)
def geo():
    p = find("islandPill")
    return tuple(round(p.property(k), 1) for k in ("y", "width", "height"))

def settle(expected, limit=4000):
    """Wait for the pill to reach its shape (animations run per frame offscreen, so slow
    frames make them take longer than their duration)."""
    waited = 0
    while geo() != expected and waited < limit:
        QTest.qWait(50)
        waited += 50
    assert geo() == expected, (geo(), expected)

def verify():
    try:
        assert geo() == (14, 380, 60), geo()
        island.setProperty("docked", True)
        settle((0, 380, 52))

        # coming back down: one steady motion, no jumps, and the cover is never resized
        # (a resize reloads its image, which flickers)
        island.setProperty("docked", False)
        ys, covers = [0.0], set()
        for _ in range(20):
            QTest.qWait(30)
            ys.append(geo()[0])
            covers.add(find("islandCover").property("width"))
        assert all(b - a < 8 for a, b in zip(ys, ys[1:])), ys
        assert max(ys) <= 15, ys
        assert covers == {40}, covers
        settle((14, 380, 60))

        # the notch: tucked into the edge, opened in place while pointed at, bars under it
        session.islandStyle = "notch"
        settle((0, 340, 36))
        assert find("islandHangingBars").property("visible")
        assert not find("islandBody").property("visible")
        # the window's mask clips drawing on Windows: it takes in the ears and the bars under the pill
        QTest.qWait(100)
        pill, bars = find("islandPill"), find("islandHangingBars")
        x, y, w, h = session.area
        assert x <= pill.property("x") - 14 and x + w >= pill.property("x") + pill.property("width") + 14, session.area
        assert y + h >= bars.property("y") + bars.property("height"), (session.area, bars.property("y"))
        island.setProperty("notchOpen", True)
        settle((0, 452, 176))
        island.setProperty("notchOpen", False)
        settle((0, 340, 36))

        # and back to a floating style
        session.islandStyle = "classic"
        settle((14, 380, 60))
        print("ISLAND_MOTION_OK")
        app.quit()
    except Exception:
        import traceback
        traceback.print_exc()
        app.exit(1)

QTimer.singleShot(300, verify)
sys.exit(app.exec())
'''


@unittest.skipIf(PySide6 is None, "PySide6 is not installed")
class IslandMotion(unittest.TestCase):
    def test_tucking_opening_and_the_notch_style(self):
        qml = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "qml")
        result = subprocess.run(
            [sys.executable, "-c", SCRIPT, qml],
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"},
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr[-3000:])
        self.assertIn("ISLAND_MOTION_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
