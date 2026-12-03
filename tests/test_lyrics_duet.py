"""Duets in the lyrics, as in Senada Mobile: who sings each line (BetterLyrics' ttm:agent, or the
"男：", "女：", "合：" that KuGou and NetEase begin a line with), and the side the line is shown on
(qml/LyricLine.qml): the lead voice on the left, the other on the right, both in the middle
(run: python -m unittest discover tests)."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

try:
    from senada import lyrics
    from tests.test_lyrics_extras import make_krc
except ImportError:  # PySide6 not installed
    lyrics = None

DUET_TTML = """<tt xmlns="http://www.w3.org/ns/ttml" xmlns:itunes="http://music.apple.com/lyric-ttml-internal"
 xmlns:ttm="http://www.w3.org/ns/ttml#metadata" itunes:timing="Line"><head><metadata>
<ttm:agent type="person" xml:id="v1"/><ttm:agent type="person" xml:id="v2"/><ttm:agent type="group" xml:id="v3"/>
</metadata></head><body>
<div ttm:agent="v1"><p begin="1" end="2">I start</p><p begin="3" end="4" ttm:agent="v2">You answer</p></div>
<div><p begin="5" end="6" ttm:agent="v3">We sing</p><p begin="7" end="8">Nobody said</p></div>
</body></tt>"""


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class Voices(unittest.TestCase):
    def test_ttml_agents_on_the_line_or_its_part_and_groups(self):
        lines = lyrics.parse_ttml(DUET_TTML)["lines"]
        self.assertEqual([(l["text"], l.get("voice")) for l in lines],
                         [("I start", "v1"), ("You answer", "v2"), ("We sing", lyrics.GROUP_VOICE),
                          ("Nobody said", None)])

    def test_kugou_lines_say_who_sings_them(self):
        krc = ("[1000,1000]<0,300,0>男：<300,700,0>你好\n"
               "[3000,1000]<0,200,0>女<200,100,0>：<300,700,0>再见\n"
               "[5000,1000]<0,400,0>合：一起<400,600,0>唱\n"
               "[7000,1000]<0,1000,0>作词：Someone\n")
        lines = lyrics.parse_krc(lyrics.decode_krc(make_krc(krc)))["lines"]
        self.assertEqual([(l["text"], l["voice"]) for l in lines],
                         [("你好", "v1"), ("再见", "v2"), ("一起唱", lyrics.GROUP_VOICE)])
        # the words still join up to the line, so the karaoke fill lands on the right letters
        for l in lines:
            self.assertEqual("".join(w["text"] for w in l["words"]), l["text"])
        self.assertEqual([(w["t"], w["text"]) for w in lines[2]["words"]], [(5000, "一起"), (5400, "唱")])

    def test_netease_word_and_line_timed_lyrics(self):
        yrc = "[1000,1000](1000,300,0)女： (1300,700,0)你好\n[3000,500](3000,500,0)作词 : Someone\n"
        self.assertEqual([(l["text"], l["voice"], l["words"][0]["text"]) for l in lyrics.parse_yrc(yrc)],
                         [("你好", "v2", "你好")])
        line = lyrics.take_cn_voice({"t": 0, "text": "合唱：一起"})
        self.assertEqual((line["text"], line["voice"]), ("一起", lyrics.GROUP_VOICE))

    def test_other_lines_are_left_as_they_are(self):
        for text in ("男", "男：", "Hello: there", "男人：不哭"):
            line = {"t": 0, "text": text}
            self.assertIs(lyrics.take_cn_voice(line), line)


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class Sides(unittest.TestCase):
    def test_a_duet_puts_the_lead_left_the_other_right_and_both_in_the_middle(self):
        lines = lyrics.with_duet_sides(lyrics.parse_ttml(DUET_TTML)["lines"])
        self.assertEqual([l["side"] for l in lines], ["start", "end", "center", "start"])

    def test_one_voice_keeps_the_lines_as_they_are(self):
        lines = [{"t": 0, "text": "a", "voice": "v2"}, {"t": 1, "text": "b", "voice": "v2"},
                 {"t": 2, "text": "c"}, {"t": 3, "text": "d"}, {"t": 4, "text": ""}]
        self.assertEqual(lyrics.with_duet_sides(lines[2:]), lines[2:])
        self.assertEqual([l["side"] for l in lyrics.with_duet_sides(lines)], ["end", "end", "start", "start", "start"])
        self.assertEqual(lyrics.with_duet_sides([{"t": 0, "text": "a", "voice": "v2"}, {"t": 1, "text": ""}]),
                         [{"t": 0, "text": "a", "voice": "v2"}, {"t": 1, "text": ""}])

    def test_a_single_line_voice_does_not_make_a_duet(self):
        solo_with_stray = [
            {"t": 0, "text": "credit", "voice": "v1"},
            {"t": 1, "text": "verse one", "voice": "v2"},
            {"t": 2, "text": "verse two", "voice": "v2"},
        ]
        self.assertEqual(lyrics.with_duet_sides(solo_with_stray), solo_with_stray)
        # GROUP_VOICE is exempt so a single chorus line still centers against a lead voice
        with_chorus = [
            {"t": 0, "text": "verse one", "voice": "v1"},
            {"t": 1, "text": "verse two", "voice": "v1"},
            {"t": 2, "text": "together", "voice": lyrics.GROUP_VOICE},
        ]
        self.assertEqual([l["side"] for l in lyrics.with_duet_sides(with_chorus)], ["start", "start", "center"])

    def test_without_v1_the_first_voice_leads(self):
        lines = [{"t": 0, "text": "a", "voice": "v2"}, {"t": 1, "text": "b", "voice": "v2"},
                 {"t": 2, "text": "c", "voice": "v3"}, {"t": 3, "text": "d", "voice": "v3"}]
        self.assertEqual([l["side"] for l in lyrics.with_duet_sides(lines)], ["start", "start", "end", "end"])


SIDE_SCRIPT = r'''
import sys
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuickControls2 import QQuickStyle

QQuickStyle.setStyle("Basic")
app = QGuiApplication([])
qml = Path(sys.argv[1])
engine = QQmlEngine()
comp = QQmlComponent(engine)
comp.setData(b"""import QtQuick
Item {
  LyricLine { id: plain; line: ({ text: "a" }) }
  LyricLine { id: lead; line: ({ text: "a", side: "start" }) }
  LyricLine { id: other; line: ({ text: "a", side: "end" }) }
  LyricLine { id: both; line: ({ text: "a", side: "center" }) }
  function aligned() { return [plain, lead, other, both].map(l => l.horizontalAlignment) }
  function centre(on) { Theme.lyricsAlign = on ? "center" : "left" }
}""", QUrl.fromLocalFile(str(qml / "duet_test.qml")))
root = comp.create()
assert root is not None, "\n".join(e.toString() for e in comp.errors())
from PySide6.QtCore import QMetaObject, Qt, Q_ARG, Q_RETURN_ARG
def aligned():
    got = QMetaObject.invokeMethod(root, "aligned", Qt.DirectConnection, Q_RETURN_ARG("QVariant"))
    return list(got.toVariant() if hasattr(got, "toVariant") else got)
LEFT, RIGHT, MID = 1, 2, 4
assert aligned() == [LEFT, LEFT, RIGHT, MID], aligned()
QMetaObject.invokeMethod(root, "centre", Qt.DirectConnection, Q_ARG("QVariant", True))
assert aligned() == [MID, LEFT, RIGHT, MID], aligned()
print("SIDES_OK")
'''


@unittest.skipIf(lyrics is None, "PySide6 is not installed")
class Shown(unittest.TestCase):
    def test_each_line_takes_its_side_and_the_rest_follow_settings(self):
        result = subprocess.run(
            [sys.executable, "-c", SIDE_SCRIPT, str(Path(__file__).parent.parent / "qml")],
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"},
            capture_output=True, text=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr[-3000:])
        self.assertIn("SIDES_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
