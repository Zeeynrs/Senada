"""How lyrics move (Settings → Lyrics → Appearance): the sung words wipe, rise or pop
(qml/LyricLine.qml), the list moves on to the next line sliding, springing or at once, lines
away from the sung one can be blurred (qml/LyricsView.qml, qml/LyricMotion.qml), and the
interlude dots can be switched off (tests/test_interlude.py)."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from PySide6.QtCore import QObject, Signal

    from senada.config import Settings
    from senada.session import Session
except ImportError:  # PySide6 not installed
    Session = None


@unittest.skipIf(Session is None, "PySide6 is not installed")
class MotionSettings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for p in (patch("senada.config.SETTINGS_FILE", Path(tmp.name) / "settings.json"),
                  patch.object(Session, "_apply_theme")):
            p.start()
            self.addCleanup(p.stop)

        class Worker(QObject):
            error = Signal(str)
        self.worker = Worker()

    def test_defaults_keep_the_lyrics_as_they_were(self):
        session = Session(Settings(), self.worker)
        self.assertEqual((session.lyricsWord, session.lyricsMotion), ("wipe", "slide"))
        self.assertFalse(session.lyricsDepth)
        self.assertTrue(session.lyricsInterlude)

    def test_choices_are_kept_and_unknown_ones_read_as_the_default(self):
        settings = Settings()
        session = Session(settings, self.worker)
        session.lyricsWord = "pop"
        session.lyricsMotion = "spring"
        session.lyricsDepth = True
        session.lyricsInterlude = False
        self.assertEqual((settings["lyrics_word"], settings["lyrics_motion"]), ("pop", "spring"))
        self.assertEqual((settings["lyrics_depth"], settings["lyrics_interlude"]), (True, False))
        settings["lyrics_word"] = "explode"
        settings["lyrics_motion"] = "teleport"
        self.assertEqual((session.lyricsWord, session.lyricsMotion), ("wipe", "slide"))


WORDS_SCRIPT = r'''
import sys
from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest

app = QGuiApplication([])
engine = QQmlApplicationEngine()
engine.load(sys.argv[1])
window = engine.rootObjects()[0]

def items(root, name):
    """Items made by a Repeater or a ListView are not QObject children: the window finds them."""
    from PySide6.QtCore import Q_ARG, Q_RETURN_ARG, QMetaObject, Qt
    found = QMetaObject.invokeMethod(window, "named", Qt.DirectConnection, Q_RETURN_ARG("QVariant"),
                                     Q_ARG("QVariant", root), Q_ARG("QVariant", name))
    found = found.toVariant() if hasattr(found, "toVariant") else found
    return list(found or [])

def verify():
    try:
        wipe = window.findChild(QObject, 'wipeLine')
        layout = wipe.findChild(QObject, 'karaokeLayout')
        words = lambda: [w for w in items(wipe, 'fxWord') if w.property('visible')]
        rect = lambda i: layout.positionToRectangle(i)

        # wipe: the line is filled as one, no words of their own
        window.setProperty('pos', 1200)
        QTest.qWait(50)
        assert words() == [], len(words())

        # rise: each word drawn on its own where the line has it, lifting once it is sung
        window.setProperty('word', 'rise')
        QTest.qWait(50)
        ws = sorted(words(), key=lambda w: w.property('start'))
        assert len(ws) == 8, len(ws)
        assert abs(ws[4].property('x') - rect(19).x()) < 0.5, (ws[4].property('x'), rect(19).x())   # "five"
        assert abs(ws[4].property('y') - rect(19).y()) < 0.5   # not sung yet: in place
        QTest.qWait(900)
        assert ws[0].property('y') < rect(0).y() - 0.5, (ws[0].property('y'), rect(0).y())   # sung: lifted
        assert 0 < ws[2].property('progress') < 1, ws[2].property('progress')               # "three", being sung
        # the line itself does not draw its text under the words
        assert wipe.property('color').alpha() == 0

        # pop: the word being sung swells, the others keep their size
        window.setProperty('word', 'pop')
        window.setProperty('pos', 1200)
        QTest.qWait(50)
        ws = sorted(words(), key=lambda w: w.property('start'))
        assert ws[2].property('scale') > 1.02, ws[2].property('scale')
        assert ws[0].property('scale') == 1 and ws[5].property('scale') == 1

        # at the end of the line the words fade out, dropping back into place, then go
        window.setProperty('word', 'rise')
        window.setProperty('pos', 3000)
        QTest.qWait(700)
        lifted = sorted(words(), key=lambda w: w.property('start'))[0]
        assert lifted.property('y') < rect(0).y() - 0.5
        window.setProperty('wipeCurrent', False)
        QTest.qWait(30)
        fading = [w for w in items(wipe, 'fxWord') if w.property('visible')]
        assert fading and 0 < fading[0].property('opacity') <= 1, len(fading)
        QTest.qWait(900)
        assert words() == [], len(words())
        window.setProperty('wipeCurrent', True)

        # a word that runs over two rows cannot move on its own: the line keeps the wipe
        window.setProperty('wipeWidth', 140)
        long_word = '我爱你' * 6   # Chinese wraps between any two characters
        window.setProperty('wipe', {'t': 0, 'end': 4000, 'text': long_word,
                                    'words': [{'t': 0, 'd': 3000, 'text': long_word}]})
        window.setProperty('pos', 1000)
        QTest.qWait(50)
        assert wipe.property('lineCount') > 1
        assert words() == [], len(words())
        assert not wipe.property('wordFx')
        # Chinese or Japanese without word timing: each character is a word of its own
        window.setProperty('wipe', {'t': 0, 'end': 4000, 'text': '我爱你 世界'})
        window.setProperty('wipeWidth', 600)
        QTest.qWait(50)
        assert len(words()) == 5, len(words())

        # right-to-left text keeps the plain wipe
        window.setProperty('wipe', {'t': 0, 'end': 4000, 'text': 'مرحبا بالعالم'})
        QTest.qWait(50)
        assert words() == [], len(words())
        print('WORDS_OK')
        app.quit()
    except Exception:
        import traceback
        traceback.print_exc()
        app.exit(1)

QTimer.singleShot(150, verify)
sys.exit(app.exec())
'''


VIEW_SCRIPT = r'''
import sys
from pathlib import Path
from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

LINES = [{"t": 1000 + i * 3000, "text": "line number %d" % i, "end": 3500 + i * 3000} for i in range(30)]

class Player(QObject):
    stateChanged = Signal()
    @Property("QVariantMap", notify=stateChanged)
    def state(self): return {"hasTrack": True, "isPlaying": False}
    @Slot(int)
    def seek(self, ms): pass

class Lyrics(QObject):
    changed = Signal(); currentChanged = Signal(); positionChanged = Signal()
    cur = -1
    @Property("QVariantList", notify=changed)
    def lines(self): return LINES
    @Property(bool, notify=changed)
    def synced(self): return True
    @Property(int, notify=currentChanged)
    def current(self): return self.cur
    @Property(str, notify=changed)
    def status(self): return "ready"
    @Property(str, notify=changed)
    def source(self): return "auto"
    @Property(int, notify=changed)
    def offset(self): return 0
    @Property(int, notify=positionChanged)
    def position(self): return LINES[max(0, self.cur)]["t"] + 100
    def go(self, i):
        self.cur = i
        self.currentChanged.emit()
        self.positionChanged.emit()

QQuickStyle.setStyle("Basic")
app = QGuiApplication([])
qml = Path(sys.argv[1])
lyrics = Lyrics()
engine = QQmlEngine()
for name, obj in (("player", Player()), ("lyrics", lyrics)):
    engine.rootContext().setContextProperty(name, obj)
comp = QQmlComponent(engine)
comp.setData(b"""import QtQuick
import QtQuick.Window
Window { id: win; width: 500; height: 400; visible: true
  // the items so named under an item (those a Repeater or a ListView makes are not QObject children)
  function named(item, name) {
      const out = [], todo = [item || contentItem]
      while (todo.length > 0) {
          const it = todo.pop()
          if (it.objectName === name)
              out.push(it)
          for (let i = 0; i < it.children.length; i++)
              todo.push(it.children[i])
      }
      return out
  }
  property string motion: "slide"
  property bool depth: false
  LyricsView { objectName: "view"; anchors.fill: parent; showSource: false; motion: win.motion; depth: win.depth } }
""", QUrl.fromLocalFile(str(qml / "motion_test.qml")))
window = comp.create()
assert window is not None, "\n".join(e.toString() for e in comp.errors())


def items(root, name):
    """Items made by a Repeater or a ListView are not QObject children: the window finds them."""
    from PySide6.QtCore import Q_ARG, Q_RETURN_ARG, QMetaObject, Qt
    found = QMetaObject.invokeMethod(window, "named", Qt.DirectConnection, Q_RETURN_ARG("QVariant"),
                                     Q_ARG("QVariant", root), Q_ARG("QVariant", name))
    found = found.toVariant() if hasattr(found, "toVariant") else found
    return list(found or [])

def rows():
    return {r.property("index"): r for r in items(None, "lyricRow")}

def lag(r):
    return abs(r.property("lag"))

def verify():
    try:
        lyrics.go(5)
        QTest.qWait(400)

        # slide: the list itself moves; the rows never lag behind it
        lyrics.go(6)
        lags = []
        for _ in range(8):
            QTest.qWait(30)
            lags += [lag(r) for r in rows().values()]
        assert max(lags) == 0, max(lags)

        # spring: the rows start where they were and spring after the list, those further
        # down a little later, and all settle
        window.setProperty("motion", "spring")
        QTest.qWait(300)
        lyrics.go(7)
        QTest.qWait(30)
        rs = rows()
        assert lag(rs[7]) > 1, lag(rs[7])
        QTest.qWait(150)
        assert lag(rs[10]) > lag(rs[7]), (lag(rs[10]), lag(rs[7]))
        QTest.qWait(1800)
        assert max(lag(r) for r in rows().values()) < 0.5, max(lag(r) for r in rows().values())

        # none: straight to the next line
        window.setProperty("motion", "none")
        lyrics.go(8)
        QTest.qWait(30)
        assert max(lag(r) for r in rows().values()) == 0

        # depth: the further from the sung line, the more blurred (none on the sung line)
        rs = rows()
        assert rs[9].property("depthBlur") == 0
        window.setProperty("depth", True)
        QTest.qWait(30)
        assert rs[8].property("depthBlur") == 0
        assert 0 < rs[9].property("depthBlur") < rs[11].property("depthBlur"), (rs[9].property("depthBlur"), rs[11].property("depthBlur"))
        print("VIEW_OK")
        app.quit()
    except Exception:
        import traceback
        traceback.print_exc()
        app.exit(1)

QTimer.singleShot(300, verify)
sys.exit(app.exec())
'''


FOOTER_SCRIPT = r'''
import sys
import time
from pathlib import Path
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

# Match senada/main.py so host desktop QQC2 styles (e.g. KDE Breeze) cannot
# inject foreign C++ QQuickItem subclasses into BusyIndicator.
QQuickStyle.setStyle("Basic")
app = QGuiApplication([])
engine = QQmlEngine()
base = QUrl.fromLocalFile(str(Path(sys.argv[1]) / "lyrics_footer_test.qml"))
components = []

def create(data):
    component = QQmlComponent(engine)
    component.setData(data, base)
    instance = component.create()
    assert instance is not None, component.errorString()
    components.append(component)
    return instance

def wait_for(condition, message, timeout=3.0):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, message
        QTest.qWait(20)

stubs = create(b"""
import QtQuick
QtObject {
    property QtObject player: QtObject { property var state: ({hasTrack: true}) }
    property QtObject effects: QtObject { property bool karaoke: false }
    property QtObject lyrics: QtObject {
        property string status: "ready"
        property string source: "auto"
        property string sourceName: "BetterLyrics"
        property bool offline: true
        property bool synced: true
        property var lines: []
        property var sources: [{key: "auto", name: "Automatic"}, {key: "lrclib", name: "LRCLIB"}]
        property int current: -1
        property int position: 0
        property int offset: 0
        function adjustOffset(delta) { offset += delta }
        function resetOffset() { offset = 0 }
    }
}
""")
for name in ("player", "effects", "lyrics"):
    engine.rootContext().setContextProperty(name, stubs.property(name))
lyrics = stubs.property("lyrics")

window = create(b"""
import QtQuick
Window {
    id: win
    width: 1720
    height: 400
    visible: true
    property int panelWidth: 240
    LyricsView { objectName: "view"; width: win.panelWidth; height: win.height }
    RightPanel { objectName: "sidebar"; x: 860; width: win.panelWidth; height: win.height }
}
""")

def descendants(item):
    yield item
    for child in item.childItems():
        yield from descendants(child)

def bounds(item):
    return QRectF(item.mapToScene(QPointF()), item.size())

wait_for(lambda: len(window.contentItem().childItems()) >= 2, "panels did not load")
for width in (240, 850):
    window.setProperty("panelWidth", width)
    for name in ("view", "sidebar"):
        panel = next(item for item in window.contentItem().childItems() if item.objectName() == name)
        wait_for(lambda: abs(panel.width() - width) < 1, (name, width, panel.width()))
        items = list(descendants(panel))
        source = next(item for item in items if item.metaObject().className().startswith("LyricsSourceButton_"))
        earlier = next(item for item in items if item.property("iconName") == "previous")
        timing = earlier.parentItem()
        share = next(item for item in items if item.property("iconName") == "share")
        wait_for(lambda: bounds(source).width() > 0 and bounds(timing).width() > 0 and bounds(share).width() > 0,
                 (name, width, "footer controls did not lay out"))
        wait_for(lambda: (bounds(source).bottom() <= bounds(timing).top()) == (width == 240),
                 (name, width, bounds(source), bounds(timing)))
        assert bounds(panel).contains(bounds(source)), (name, width, bounds(source))
        for controls in (timing, share):
            assert not bounds(source).intersects(bounds(controls)), (name, width, bounds(source), bounds(controls))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, bounds(earlier).center().toPoint())
        assert lyrics.property("offset") == -500, (name, width)
        later = next(item for item in items if item.property("iconName") == "next")
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, bounds(later).center().toPoint())
        assert lyrics.property("offset") == 0, (name, width)
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, bounds(later).center().toPoint())
        assert lyrics.property("offset") == 500, (name, width)
        reset = timing.childItems()[1]
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, bounds(reset).center().toPoint())
        assert lyrics.property("offset") == 0, (name, width)
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, bounds(source).center().toPoint())
        menu = next(item for item in source.children() if item.inherits("QQuickMenu"))
        wait_for(lambda: menu.property("opened"), (name, width, "source menu did not open"))
        menu.close()
        wait_for(lambda: not menu.property("opened"), (name, width, "source menu did not close"))
window.close()
del window, stubs, lyrics, components
del engine
print("FOOTER_OK")
'''


def run_qml(script, arg):
    return subprocess.run(
        [sys.executable, "-c", script, str(arg)],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"},
        capture_output=True, text=True, timeout=40,
    )


@unittest.skipIf(Session is None, "PySide6 is not installed")
class WordEffects(unittest.TestCase):
    def test_words_wipe_rise_or_pop(self):
        result = run_qml(WORDS_SCRIPT, Path(__file__).parent / "qml" / "karaoke_smoke.qml")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr[-3000:])
        self.assertIn("WORDS_OK", result.stdout)


@unittest.skipIf(Session is None, "PySide6 is not installed")
class LineMotion(unittest.TestCase):
    def test_slide_spring_none_and_depth(self):
        result = run_qml(VIEW_SCRIPT, Path(__file__).parent.parent / "qml")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr[-3000:])
        self.assertIn("VIEW_OK", result.stdout)

    def test_source_and_timing_controls_fit_at_narrow_and_wide_widths(self):
        result = run_qml(FOOTER_SCRIPT, Path(__file__).parent.parent / "qml")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr[-3000:])
        self.assertIn("FOOTER_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
