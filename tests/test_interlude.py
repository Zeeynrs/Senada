"""In an instrumental break of synced lyrics, three dots show that the song goes on: only in
a break long enough to notice, and gone just before the next line (qml/InterludeDots.qml)."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

try:
    import PySide6  # noqa: F401
except ImportError:  # PySide6 not installed
    PySide6 = None

SCRIPT = r'''
import sys
from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest

app = QGuiApplication([])
engine = QQmlApplicationEngine()
engine.load(sys.argv[1])
assert engine.rootObjects(), 'Interlude QML did not load'
window = engine.rootObjects()[0]

def verify():
    try:
        dots = window.findChild(QObject, 'dots')
        def at(ms):
            window.setProperty('pos', ms)
            return dots.property('active')

        # a 6 s break: the dots come a moment after the line, and leave before the next one
        assert not at(9000)
        assert not at(10100)
        assert at(10400)
        assert at(15600)
        assert not at(15800)
        assert not at(17000)
        # the sung line rests from when the dots come until the next line, also while they leave
        assert not at(10100) and not dots.property('resting')
        assert at(10400) and dots.property('resting')
        at(15800)
        assert dots.property('resting')
        at(16000)
        assert not dots.property('resting')
        # they light up as the break runs out
        at(10400)
        early = dots.property('progress')
        at(15000)
        assert 0 <= early < dots.property('progress') <= 1, (early, dots.property('progress'))
        # a short pause between two lines is no break
        window.setProperty('breakEnd', 12500)
        assert not any(at(ms) for ms in range(10000, 12500, 100))
        # switched off in Settings: no dots, and the line does not rest
        window.setProperty('breakEnd', 16000)
        window.setProperty('shown', False)
        assert not at(12000) and not dots.property('resting')
        print('INTERLUDE_OK')
        app.quit()
    except Exception:
        import traceback
        traceback.print_exc()
        app.exit(1)

QTimer.singleShot(150, verify)
sys.exit(app.exec())
'''


@unittest.skipIf(PySide6 is None, "PySide6 is not installed")
class InterludeDots(unittest.TestCase):
    def test_dots_show_only_in_a_long_break(self):
        fixture = Path(__file__).parent / "qml" / "interlude_smoke.qml"
        result = subprocess.run(
            [sys.executable, "-c", SCRIPT, str(fixture)],
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"},
            capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("INTERLUDE_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
