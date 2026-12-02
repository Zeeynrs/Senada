"""A picked audio output that is gone does not stop the music: mpv plays on the system default
until it is back (run: python -m unittest discover tests)."""

import unittest
from unittest import mock

from PySide6.QtCore import QCoreApplication

from senada.engine import AudioEngine

APP = QCoreApplication.instance() or QCoreApplication([])
HEADSET = "wasapi/{ab844b53-2cb8-47a5-92f7-a90031f877cc}"
SPEAKERS = "wasapi/{0d1f6a3e-0000-4000-8000-000000000001}"


def engine(picked="auto"):
    with mock.patch.object(AudioEngine, "_start_mpv"), mock.patch("atexit.register"):
        e = AudioEngine()
    sent = []
    e._send_command = sent.append
    if picked != "auto":
        e.set_audio_device(picked)
    e._on_connected()  # a fresh mpv: told the picked output at once
    failed = []
    e.loadFailed.connect(lambda: failed.append(True))
    return e, sent, failed


def devices(e, *names):
    e._handle_message({"event": "property-change", "name": "audio-device-list",
                       "data": [{"name": "auto", "description": "Autoselect device"}]
                       + [{"name": n, "description": n} for n in names]})


def outputs(sent):
    return [c[2] for c in sent if isinstance(c, list) and c[:2] == ["set_property", "audio-device"]]


def loads(sent):
    return [c for c in sent if isinstance(c, dict) and c.get("name") == "loadfile"
            or isinstance(c, list) and c[:1] == ["loadfile"]]


class MissingOutput(unittest.TestCase):
    def test_a_picked_output_that_is_not_listed_falls_back_to_the_default(self):
        e, sent, _ = engine(HEADSET)
        devices(e, SPEAKERS)
        self.assertEqual(outputs(sent)[-1], "auto")
        self.assertEqual(e.audio_device(), HEADSET)  # still the user's pick

    def test_it_returns_to_the_picked_output_when_it_is_back(self):
        e, sent, _ = engine(HEADSET)
        devices(e, SPEAKERS)
        devices(e, SPEAKERS, HEADSET)  # plugged in again
        self.assertEqual(outputs(sent)[-1], HEADSET)

    def test_a_listed_output_is_used_and_not_sent_twice(self):
        e, sent, _ = engine(HEADSET)
        devices(e, SPEAKERS, HEADSET)
        devices(e, SPEAKERS, HEADSET)
        self.assertEqual(outputs(sent), [HEADSET, HEADSET])  # the pick, then mpv's restart

    def test_the_system_default_is_never_touched(self):
        e, sent, _ = engine()
        devices(e, SPEAKERS)
        self.assertEqual(outputs(sent), [])

    def test_picking_an_output_that_is_gone_keeps_the_music_on_the_default(self):
        e, sent, _ = engine()
        devices(e, SPEAKERS)
        e.set_audio_device(HEADSET)
        self.assertEqual(outputs(sent)[-1], "auto")
        self.assertEqual(e.audio_device(), HEADSET)

    def test_mpv_reporting_its_device_does_not_replace_the_pick(self):
        e, _, _ = engine(HEADSET)
        e._handle_message({"event": "property-change", "name": "audio-device", "data": "auto"})
        self.assertEqual(e.audio_device(), HEADSET)


class OutputWouldNotOpen(unittest.TestCase):
    def fail(self, e, error="audio output initialization failed"):
        e._handle_message({"event": "end-file", "reason": "error", "file_error": error})

    def test_the_same_song_plays_again_on_the_default(self):
        e, sent, failed = engine(HEADSET)
        devices(e, HEADSET)  # listed, yet it does not open
        e.play("https://audio/1", 5000)
        self.fail(e)
        self.assertEqual(failed, [])  # not skipped
        self.assertEqual(outputs(sent)[-1], "auto")
        self.assertEqual(loads(sent)[-1]["url"], "https://audio/1")
        self.assertEqual(loads(sent)[-1]["options"], {"start": "5.000"})

    def test_it_is_tried_once_and_then_the_song_fails_as_before(self):
        e, sent, failed = engine(HEADSET)
        devices(e, HEADSET)
        e.play("https://audio/1")
        self.fail(e)
        self.fail(e)
        self.assertEqual(failed, [True])
        self.assertEqual(len(loads(sent)), 2)

    def test_other_errors_are_left_to_the_player(self):
        e, sent, failed = engine(HEADSET)
        devices(e, HEADSET)
        e.play("https://audio/1")
        self.fail(e, "loading failed")
        self.assertEqual(failed, [True])
        self.assertEqual(len(loads(sent)), 1)

    def test_on_the_default_already_there_is_nothing_else_to_try(self):
        e, sent, failed = engine()
        e.play("https://audio/1")
        self.fail(e)
        self.assertEqual(failed, [True])

    def test_the_picked_output_comes_back_when_mpv_lists_it_again(self):
        e, sent, _ = engine(HEADSET)
        devices(e, HEADSET)
        e.play("https://audio/1")
        self.fail(e)
        devices(e, SPEAKERS, HEADSET)  # Windows reports the devices again (plugged back in)
        self.assertEqual(outputs(sent)[-1], HEADSET)


if __name__ == "__main__":
    unittest.main()
