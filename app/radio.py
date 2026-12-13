"""FM radio through a USB RTL-SDR stick (e.g. RTL-SDR Blog V4).

rtl_fm tunes and demodulates the station; aplay sends it to the sound card.
Music playback (MPD) is stopped while the radio plays so the two never fight
over the output. With no stick plugged in, the radio runs in demo mode: the
screen works, nothing plays.
"""
import glob
import json
import os
import shutil
import signal
import subprocess
import threading
from pathlib import Path

FM_MIN, FM_MAX, FM_STEP = 87.5, 108.0, 0.1
# USB vendor:product IDs of RTL2832U sticks
RTL_IDS = {("0bda", "2838"), ("0bda", "2832")}


def tuner_present():
    for dev in glob.glob("/sys/bus/usb/devices/*"):
        try:
            vid = open(os.path.join(dev, "idVendor")).read().strip().lower()
            pid = open(os.path.join(dev, "idProduct")).read().strip().lower()
        except OSError:
            continue
        if (vid, pid) in RTL_IDS:
            return True
    return False


class Radio:
    def __init__(self, data_dir, output="default", gain="auto", music=None):
        self.path = Path(data_dir).expanduser() / "radio.json"
        self.output = output
        self.gain = gain
        self.music = music
        self._proc = None
        self._lock = threading.Lock()
        self.error = None
        state = {"freq": 101.1, "presets": [88.5, 93.3, 97.9, 101.1, 104.7, 107.3]}
        try:
            state.update(json.loads(self.path.read_text()))
        except (OSError, ValueError):
            pass
        self.freq = float(state["freq"])
        self.presets = [float(p) if p else None for p in state["presets"]][:6]
        self.playing = False

    # -- state --------------------------------------------------------------
    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"freq": self.freq, "presets": self.presets}))
        except OSError:
            pass

    def status(self):
        live = bool(shutil.which("rtl_fm")) and tuner_present()
        if self._proc and self._proc.poll() is not None:
            # the pipeline died (stick unplugged, bad signal chain...)
            err = self._proc.stderr.read().decode(errors="replace").strip() if self._proc.stderr else ""
            self.error = err.splitlines()[-1] if err else "Tuner stopped"
            self._proc = None
        return {"live": live, "playing": self.playing, "freq": round(self.freq, 1),
                "presets": self.presets, "min": FM_MIN, "max": FM_MAX, "error": self.error}

    # -- control ------------------------------------------------------------
    def tune(self, freq):
        self.freq = round(max(FM_MIN, min(FM_MAX, float(freq))), 1)
        self._save()
        if self.playing:
            self._restart()
        return self.status()

    def play(self):
        self.playing = True
        if self.music:
            try:
                self.music.call("stop")
            except Exception:
                pass
        self._restart()
        return self.status()

    def stop(self):
        self.playing = False
        self._kill()
        return self.status()

    def set_preset(self, slot, freq=None):
        if 0 <= slot < len(self.presets):
            self.presets[slot] = round(float(freq if freq is not None else self.freq), 1)
            self._save()
        return self.status()

    # -- pipeline -----------------------------------------------------------
    def _kill(self):
        with self._lock:
            if self._proc and self._proc.poll() is None:
                try:
                    os.killpg(self._proc.pid, signal.SIGTERM)
                    self._proc.wait(timeout=2)
                except Exception:
                    pass
            self._proc = None

    def _restart(self):
        self._kill()
        self.error = None
        if not (shutil.which("rtl_fm") and tuner_present()):
            return  # demo mode
        gain = "" if self.gain == "auto" else f"-g {self.gain}"
        cmd = (f"rtl_fm -M wbfm -f {self.freq:.1f}M -s 200k -r 48000 {gain} -E deemp - 2>/dev/null"
               f" | aplay -q -D {self.output} -r 48000 -f S16_LE -t raw -c 1")
        with self._lock:
            self._proc = subprocess.Popen(["sh", "-c", cmd], stderr=subprocess.PIPE,
                                          start_new_session=True)
