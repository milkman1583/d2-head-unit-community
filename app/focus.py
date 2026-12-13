"""One source at a time.

The head unit has several things that can make sound: the music library (MPD),
FM radio, Plexamp, CarPlay / Android Auto, and web apps such as YouTube. Like a
factory stereo, only one plays at a time: whichever was started last wins, and
the others are paused (or stopped, for radio).

This works no matter where playback was started: the head unit's own buttons,
Plexamp's screen, or the Plexamp app on your phone. A watcher checks every
second and settles any overlap.

Now Playing always shows the source that has the floor.
"""
import os
import threading
import time
from pathlib import Path

import carplay

SOURCES = ("library", "radio", "plexamp")
LABELS = {"library": "Library", "radio": "FM radio", "plexamp": "Plexamp", "carplay": "CarPlay / Android Auto"}


class Focus:
    def __init__(self, music, radio, plexamp, music_dir="~/Music"):
        self.music, self.radio, self.plexamp = music, radio, plexamp
        self.active = None            # "library", "radio", "plexamp", "carplay", "app"
        self.app_name = None
        self._was = {s: False for s in SOURCES}
        self._lock = threading.RLock()
        self.music_dir = Path(music_dir).expanduser()
        self._dir_sig = None
        self._next_scan = 0
        threading.Thread(target=self._watch, daemon=True).start()

    # -- who is playing -------------------------------------------------------
    def _mpd_playing(self):
        try:
            return self.music.call("status").get("state") == "play"
        except Exception:
            return False

    def _states(self):
        self.plexamp.timeline()
        return {"library": self._mpd_playing(), "radio": bool(self.radio.playing),
                "plexamp": self.plexamp.playing()}

    # -- taking the floor -------------------------------------------------------
    def claim(self, source, app_name=None):
        """Give `source` the floor: pause or stop everything else."""
        with self._lock:
            if source != "library" and self._mpd_playing():
                try:
                    self.music.call("pause", 1)
                except Exception:
                    pass
            if source != "radio" and self.radio.playing:
                self.radio.stop()
            if source != "plexamp" and self.plexamp.playing():
                self.plexamp.command("pause")
            self.active = source
            self.app_name = app_name if source == "app" else None

    def quiet(self):
        """Key off: pause or stop everything (like a factory radio going silent)."""
        with self._lock:
            if self._mpd_playing():
                try:
                    self.music.call("pause", 1)
                except Exception:
                    pass
            if self.radio.playing:
                self.radio.stop()
            if self.plexamp.playing():
                self.plexamp.command("pause")
            self.active, self.app_name = None, None

    def home(self):
        """The kiosk came back to the head unit screen: any web app has closed."""
        with self._lock:
            if self.active == "app":
                self.active, self.app_name = None, None

    def _watch(self):
        while True:
            try:
                now = self._states()
                with self._lock:
                    started = [s for s in SOURCES if now[s] and not self._was[s]]
                    if started:
                        # Newest start wins; if several at once, prefer one that isn't already active.
                        pick = next((s for s in started if s != self.active), started[0])
                        self.claim(pick)
                        now = self._states()
                    elif self.active in SOURCES and not now[self.active] and any(now.values()):
                        self.claim(next(s for s in SOURCES if now[s]))
                    if self.active == "carplay" and not carplay.running():
                        self.active = None
                    self._was = now
                self._rescan_if_changed()
            except Exception:
                pass
            time.sleep(1)

    def _rescan_if_changed(self):
        """Shared folders (VM) don't announce new files, so look for new album folders."""
        if time.time() < self._next_scan:
            return
        self._next_scan = time.time() + 20
        sig = []
        try:
            for top in sorted(os.scandir(self.music_dir), key=lambda e: e.name):
                if top.is_dir():
                    sig.append((top.name, top.stat().st_mtime))
                    for sub in os.scandir(top.path):
                        if sub.is_dir():
                            sig.append((sub.path, sub.stat().st_mtime))
        except OSError:
            return
        if self._dir_sig is not None and sig != self._dir_sig:
            try:
                self.music.update()
            except Exception:
                pass
        self._dir_sig = sig

    # -- what Now Playing shows ---------------------------------------------------
    def shown(self):
        """Which source Now Playing should show."""
        if self.active in ("radio", "plexamp", "carplay", "app"):
            return self.active
        return "library"

    def status(self):
        src = self.shown()
        base = {"source": src, "source_label": LABELS.get(src, self.app_name or "App")}
        if src == "library":
            return {**self.music.status(), **base}
        empty = {"connected": True, "elapsed": 0, "duration": 0, "random": False, "repeat": False,
                 "bitrate_kbps": 0, "source_format": None, "output_format": None, "bit_perfect": None,
                 "can_seek": False, "can_skip": False}
        if src == "plexamp":
            p = self.plexamp.last()
            if not p.get("available"):
                return {**empty, **base, "state": "stop",
                        "song": {"file": "plexamp:", "title": "Plexamp isn't running", "artist": "", "album": ""}}
            state = {"playing": "play", "buffering": "play", "paused": "pause"}.get(p.get("state"), "stop")
            fmt = p.get("format")
            return {**empty, **base, "state": state, "elapsed": p.get("elapsed", 0), "duration": p.get("duration", 0),
                    "random": p.get("shuffle", False), "repeat": p.get("repeat", False),
                    "source_format": fmt and {"rate": fmt["rate"], "bits": fmt["bits"]},
                    "can_seek": True, "can_skip": True,
                    "song": {"file": "plexamp:" + (p.get("key") or ""),
                             "title": p.get("title") or ("Playing in Plexamp" if state != "stop" else "Plexamp"),
                             "artist": p.get("artist", ""), "album": p.get("album", ""),
                             "art": "/api/plexamp/art?k=" + (p.get("key") or "") if p.get("thumb") else None}}
        if src == "radio":
            playing = bool(self.radio.playing)
            return {**empty, **base, "state": "play" if playing else "stop",
                    "song": {"file": "radio:", "title": f"FM {self.radio.freq:.1f}",
                             "artist": "FM radio" if playing else "Radio stopped", "album": ""}}
        if src == "carplay":
            return {**empty, **base, "state": "play",
                    "song": {"file": "carplay:", "title": "CarPlay / Android Auto",
                             "artist": "Playing from your phone", "album": "Controls are on the CarPlay screen"}}
        return {**empty, **base, "state": "play",
                "song": {"file": "app:", "title": self.app_name or "App", "artist": "Open on screen", "album": ""}}

    # -- the transport buttons on Now Playing ---------------------------------------
    def action(self, name):
        src = self.shown()
        if src == "plexamp":
            st = self.plexamp.last().get("state")
            if name == "toggle":
                if st in ("playing", "buffering"):
                    self.plexamp.command("pause")
                else:
                    self.claim("plexamp")
                    self.plexamp.command("play")
            elif name == "next":
                self.plexamp.command("skipNext")
            elif name == "prev":
                self.plexamp.command("skipPrevious")
            elif name == "stop":
                self.plexamp.command("stop")
            elif name in ("random", "repeat"):
                pass
            else:
                raise ValueError(name)
            return
        if src == "radio":
            if name == "toggle":
                if self.radio.playing:
                    self.radio.stop()
                else:
                    self.claim("radio")
                    self.radio.play()
            elif name == "stop":
                self.radio.stop()
            return
        if src in ("carplay", "app"):
            return
        # library
        if name == "toggle" and not self._mpd_playing():
            self.claim("library")
        self.music.action(name)
        if name in ("next", "prev") and self._mpd_playing():
            self.claim("library")

    def seek(self, seconds):
        if self.shown() == "plexamp":
            self.plexamp.command("seekTo", offset=int(seconds * 1000))
        elif self.shown() == "library":
            self.music.seek(seconds)
