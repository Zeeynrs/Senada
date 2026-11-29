"""Equalizer, tempo, loudness and silence settings shared by every full view style.

The full view draws these controls in several ways (the classic panel, the turntable's
spokes, the poster's fine sliders); they all read and change this one object, so a change
in one style shows in the others and survives a restart. Saving waits a moment so that
dragging a slider does not write the settings file on every step. Every change also goes
straight to the audio engine (mpv): the bands as an equalizer filter, the tempo as its speed.
Even loudness and skipping silence are switched in Settings → Audio and kept here as well.
Karaoke mode (the voice taken out) is switched from the lyrics and the audio menu; it is not
kept for the next start, so Senada never opens with the singer gone.
"""

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

BANDS = ("60", "150", "400", "1k", "2k", "15k")
# band gains from -1 to +1 (shown as ±12 dB)
PRESETS = {
    "Custom": [0.36, 0.14, -0.02, -0.10, -0.08, -0.08],
    "Bass Boost": [0.65, 0.45, 0.10, -0.05, 0.00, 0.05],
    "Rock": [0.45, 0.22, -0.15, 0.12, 0.32, 0.42],
    "Vocal": [-0.15, 0.05, 0.38, 0.48, 0.25, -0.05],
    "Flat": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
}
MAX_DB = 12
TEMPO_MIN, TEMPO_MAX = 0.5, 2.0
# flat by default: the sound is left as it is until the user changes it
DEFAULTS = {"enabled": True, "preset": "Flat", "bands": PRESETS["Flat"], "tempo": 1.0, "keepPitch": False,
            "normalize": False, "skipSilence": False, "crossfade": 0, "customPresets": {}, "karaoke": False}
NOT_KEPT = ("karaoke",)  # effects that last until Senada closes
CROSSFADE_MAX = 12  # seconds (see crossfade.py)


def gains_db(state: dict) -> list[float] | None:
    """The equalizer's band gains in dB, or None when it is off or flat (no filter at all)."""
    if not state["enabled"]:
        return None
    gains = [round(float(b) * MAX_DB, 2) for b in state["bands"]]
    return gains if any(abs(g) >= 0.05 for g in gains) else None


class AudioEffects(QObject):
    changed = Signal()
    presetsChanged = Signal()

    def __init__(self, settings, engine=None, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.engine = engine
        saved = settings["effects"] or {}
        self._state = {**DEFAULTS, **{k: v for k, v in saved.items() if k in DEFAULTS and k not in NOT_KEPT}}
        bands = self._state["bands"]
        if not isinstance(bands, list) or len(bands) != len(BANDS):
            self._state["bands"] = list(DEFAULTS["bands"])
        self._state["customPresets"] = self._custom_presets()
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(600)
        self._save_timer.timeout.connect(self._save)
        self._apply()

    def _apply(self):
        if self.engine is None:
            return
        self.engine.set_tempo(self._state["tempo"], self._state["keepPitch"])
        self.engine.set_equalizer(gains_db(self._state))
        self.engine.set_normalize(bool(self._state["normalize"]))
        self.engine.set_skip_silence(bool(self._state["skipSilence"]))
        if hasattr(self.engine, "set_crossfade"):
            self.engine.set_crossfade(int(self._state["crossfade"] or 0))
        if hasattr(self.engine, "set_karaoke"):
            self.engine.set_karaoke(bool(self._state["karaoke"]))

    def _save(self):
        self.settings["effects"] = {k: v for k, v in self._state.items() if k not in NOT_KEPT}

    def _update(self, **values):
        changed = {k: v for k, v in values.items() if self._state.get(k) != v}
        if not changed:
            return
        self._state.update(changed)
        self._apply()
        self.changed.emit()
        self._save_timer.start()

    # ---- QML ------------------------------------------------------------------------

    @Property("QVariantList", constant=True)
    def bandLabels(self):
        return list(BANDS)

    @Property("QVariantList", notify=presetsChanged)
    def presetNames(self):
        custom = sorted(k for k in self._custom_presets() if k not in PRESETS)
        return list(PRESETS) + custom

    def _custom_presets(self) -> dict[str, list[float]]:
        raw = self._state.get("customPresets")
        if not isinstance(raw, dict):
            return {}
        return {k: [float(v) for v in vals[:len(BANDS)]]
                for k, vals in raw.items()
                if isinstance(k, str) and isinstance(vals, list) and len(vals) == len(BANDS)}

    @Property(bool, notify=changed)
    def enabled(self):
        return bool(self._state["enabled"])

    @Property(str, notify=changed)
    def preset(self):
        return self._state["preset"]

    @Property("QVariantList", notify=changed)
    def bands(self):
        return list(self._state["bands"])

    @Property(float, notify=changed)
    def tempo(self):
        return float(self._state["tempo"])

    @Property(bool, notify=changed)
    def keepPitch(self):
        return bool(self._state["keepPitch"])

    @Slot(bool)
    def setEnabled(self, on):
        self._update(enabled=bool(on))

    @Slot(int, float)
    def setBand(self, index, value):
        if not 0 <= index < len(BANDS):
            return
        bands = list(self._state["bands"])
        bands[index] = round(max(-1.0, min(1.0, float(value))), 3)
        self._update(bands=bands, preset="Custom")

    @Slot(str)
    def usePreset(self, name):
        custom = self._custom_presets()
        if name in PRESETS:
            self._update(preset=name, bands=list(PRESETS[name]))
        elif name in custom:
            self._update(preset=name, bands=list(custom[name]))

    @Slot()
    def nextPreset(self):
        names = list(self.presetNames)
        i = (names.index(self._state["preset"]) + 1) % len(names) if self._state["preset"] in names else 0
        self.usePreset(names[i])

    @Slot(str, result=bool)
    def isCustomPreset(self, name):
        return name in self._custom_presets() and name not in PRESETS

    @Slot(str, result=bool)
    def savePreset(self, name):
        clean = str(name or "").strip()
        if not clean or clean in PRESETS or clean == "Custom":
            return False
        custom = self._custom_presets()
        custom[clean] = [round(float(v), 2) for v in self._state["bands"]]
        self._update(customPresets=custom, preset=clean)
        self._save_timer.stop()
        self._save()
        self.presetsChanged.emit()
        return True

    @Slot(str)
    def deletePreset(self, name):
        custom = self._custom_presets()
        if name not in custom:
            return
        custom.pop(name, None)
        patch = {"customPresets": custom}
        if self._state.get("preset") == name:
            patch["preset"] = "Custom"
        self._update(**patch)
        self._save_timer.stop()
        self._save()
        self.presetsChanged.emit()

    @Slot(float)
    def setTempo(self, value):
        self._update(tempo=round(max(TEMPO_MIN, min(TEMPO_MAX, float(value))), 2))

    @Slot(bool)
    def setKeepPitch(self, on):
        self._update(keepPitch=bool(on))

    @Property(bool, notify=changed)
    def normalize(self):
        return bool(self._state["normalize"])

    @Slot(bool)
    def setNormalize(self, on):
        self._update(normalize=bool(on))

    @Property(bool, notify=changed)
    def skipSilence(self):
        return bool(self._state["skipSilence"])

    @Slot(bool)
    def setSkipSilence(self, on):
        self._update(skipSilence=bool(on))

    @Property(bool, notify=changed)
    def karaoke(self):
        """The singer's voice taken out of the song, to sing along to the lyrics."""
        return bool(self._state["karaoke"])

    @Slot(bool)
    def setKaraoke(self, on):
        self._update(karaoke=bool(on))

    @Slot()
    def toggleKaraoke(self):
        self._update(karaoke=not self._state["karaoke"])

    @Property(int, notify=changed)
    def crossfade(self):
        """Seconds the next song fades in over the end of this one (0: off, gapless)."""
        return int(self._state["crossfade"] or 0)

    @Slot(int)
    def setCrossfade(self, seconds):
        self._update(crossfade=max(0, min(CROSSFADE_MAX, int(seconds))))
