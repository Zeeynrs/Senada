"""Karaoke follows the singer: a line timed only per line fills up to its estimated end, and
the fill runs on smoothly between the player's position reports (qml/LyricLine.qml)."""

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
assert engine.rootObjects(), 'Karaoke QML did not load'
window = engine.rootObjects()[0]

def verify():
    try:
        line = window.findChild(QObject, 'karaokeLine')
        clock = lambda: line.property('clock')

        # paused half way to the line's end: half the letters, not 1/40 of the way to the next line
        window.setProperty('pos', 500)
        QTest.qWait(50)
        assert line.property('sungLetters') == 5, line.property('sungLetters')
        window.setProperty('pos', 1000)
        QTest.qWait(50)
        assert line.property('sungLetters') == 10, line.property('sungLetters')

        # playing: between two reports the clock runs on by itself …
        window.setProperty('line', {'t': 0, 'text': 'abcdefghij', 'words': [], 'end': 8000})
        window.setProperty('pos', 2000)
        window.setProperty('playing', True)
        QTest.qWait(200)
        assert 2000 < clock() <= 2400, clock()
        # … but no more than a little past the last report
        QTest.qWait(600)
        assert clock() <= 2400 + 1, clock()
        # a report a touch behind the clock does not take the fill back
        ahead = clock()
        window.setProperty('pos', ahead - 100)
        assert clock() >= ahead, (clock(), ahead)
        # a small step back (the lyrics made earlier, a short seek back) is followed at once
        window.setProperty('pos', ahead - 700)
        assert clock() == ahead - 700, (clock(), ahead)
        # a seek is followed at once, and so is a pause
        window.setProperty('pos', 200)
        assert clock() == 200, clock()
        QTest.qWait(150)
        window.setProperty('playing', False)
        assert clock() == 200, clock()
        print('KARAOKE_OK')
        app.quit()
    except Exception:
        import traceback
        traceback.print_exc()
        app.exit(1)

QTimer.singleShot(150, verify)
sys.exit(app.exec())
'''


@unittest.skipIf(PySide6 is None, "PySide6 is not installed")
class KaraokeClock(unittest.TestCase):
    def test_fill_follows_line_end_and_runs_smoothly_between_reports(self):
        fixture = Path(__file__).parent / "qml" / "karaoke_smoke.qml"
        result = subprocess.run(
            [sys.executable, "-c", SCRIPT, str(fixture)],
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"},
            capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("KARAOKE_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
