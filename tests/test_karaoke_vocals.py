"""Karaoke mode: the singer's voice taken out of the song (senada/engine.py KARAOKE_GRAPH,
switched in senada/effects.py), so you can sing along to the karaoke lyrics."""

import unittest
from unittest import mock

try:
    from PySide6.QtCore import QCoreApplication

    from senada import effects as fx
    from senada.engine import (EQ_LABEL, KARAOKE_GRAPH, KARAOKE_LABEL, NORM_GRAPH, NORM_LABEL, SILENCE_GRAPH,
                               SILENCE_LABEL, AudioEngine, eq_graph, filter_chain)
    APP = QCoreApplication.instance() or QCoreApplication([])
except ImportError:  # PySide6 not installed
    fx = None


class FakeSettings(dict):
    def __getitem__(self, key):
        return self.get(key)


class Engine:
    def __init__(self):
        self.karaoke = []

    def set_karaoke(self, on):
        self.karaoke.append(on)

    def __getattr__(self, name):   # the other effects: not looked at here
        return lambda *a, **k: None


EQ = [3.0, 0, 0, 0, 0, 0]


@unittest.skipIf(fx is None, "PySide6 is not installed")
class Filters(unittest.TestCase):
    def test_voice_is_taken_out_before_loudness_and_equalizer(self):
        chain = filter_chain(True, True, EQ, karaoke=True)
        self.assertEqual(chain, f"@{SILENCE_LABEL}:lavfi=[{SILENCE_GRAPH}],@{KARAOKE_LABEL}:lavfi=[{KARAOKE_GRAPH}],"
                                f"@{NORM_LABEL}:lavfi=[{NORM_GRAPH}],@{EQ_LABEL}:lavfi=[{eq_graph(EQ)}]")
        self.assertEqual(filter_chain(False, False, None, karaoke=True), f"@{KARAOKE_LABEL}:lavfi=[{KARAOKE_GRAPH}]")
        self.assertNotIn(KARAOKE_LABEL, filter_chain(True, False, None))

    def test_the_bass_stays(self):
        # only what is above the voice's low end loses its centre; the bass and kick pass as they are
        self.assertIn("highpass", KARAOKE_GRAPH)
        self.assertIn("lowpass", KARAOKE_GRAPH)

    def test_switching_on_and_off_in_mpv(self):
        with mock.patch.object(AudioEngine, "_start_mpv"), mock.patch("atexit.register"):
            e = AudioEngine()
        sent = []
        e._send_command = sent.append
        e.set_karaoke(True)
        self.assertEqual(sent, [["af", "set", f"@{KARAOKE_LABEL}:lavfi=[{KARAOKE_GRAPH}]"]])
        e.set_karaoke(True)   # no change: nothing sent
        self.assertEqual(len(sent), 1)
        e.set_karaoke(False)
        self.assertEqual(sent[-1], ["af", "clr", ""])


@unittest.skipIf(fx is None, "PySide6 is not installed")
class Switch(unittest.TestCase):
    def test_on_and_off(self):
        engine = Engine()
        effects = fx.AudioEffects(FakeSettings(), engine)
        self.assertFalse(effects.karaoke)
        effects.setKaraoke(True)
        self.assertTrue(effects.karaoke)
        self.assertEqual(engine.karaoke[-1], True)
        effects.toggleKaraoke()
        self.assertFalse(effects.karaoke)
        self.assertEqual(engine.karaoke[-1], False)

    def test_not_kept_for_the_next_start(self):
        # Senada does not open with the voice gone and nobody knowing why
        settings = FakeSettings()
        effects = fx.AudioEffects(settings, Engine())
        effects.setKaraoke(True)
        effects._save()
        self.assertNotIn("karaoke", settings["effects"])
        again = fx.AudioEffects(FakeSettings(effects={**settings["effects"], "karaoke": True}), Engine())
        self.assertFalse(again.karaoke)


if __name__ == "__main__":
    unittest.main()
