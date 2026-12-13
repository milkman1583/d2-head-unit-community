"""Plexamp headless: what it's playing, and remote control.

Plexamp headless runs as its own service (port 32500) and plays from your Plex
server. It answers Plex's standard player commands, so the head unit can pause
it, skip tracks and read what's playing, and show that on Now Playing.
"""
import itertools
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

HEADERS = {
    "X-Plex-Client-Identifier": "d2-head-unit",
    "X-Plex-Device-Name": "D2 head unit",
    "X-Plex-Product": "D2 head unit",
    "Accept": "application/xml",
}


def _get(url, timeout=2.0):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


class Plexamp:
    def __init__(self, base="http://localhost:32500",
                 settings_dir="~/.local/share/Plexamp/Settings"):
        self.base = base.rstrip("/")
        self.settings_dir = os.path.expanduser(settings_dir)
        self._good_base = {}     # plex.direct address -> base URL that worked
        self._ids = itertools.count(1)
        self._meta = {}          # key -> metadata dict
        self._retry = {}         # key -> time to try again after a failed lookup
        self._last = {"available": False}
        self._lock = threading.Lock()

    # -- reading ------------------------------------------------------------
    def timeline(self):
        """Poll Plexamp once. Returns a dict; available=False if it isn't running."""
        try:
            raw = _get(f"{self.base}/player/timeline/poll?wait=0&commandID={next(self._ids)}")
            root = ET.fromstring(raw)
        except Exception:
            self._last = {"available": False}
            return self._last
        tl = None
        for t in root.iter("Timeline"):
            if t.get("type") == "music":
                tl = t
                break
        if tl is None:
            self._last = {"available": True, "state": "stopped"}
            return self._last
        a = tl.attrib
        info = {
            "available": True,
            "state": a.get("state", "stopped"),          # playing / paused / stopped / buffering
            "elapsed": int(a.get("time", 0) or 0) / 1000,
            "duration": int(a.get("duration", 0) or 0) / 1000,
            "key": a.get("key"),
            "shuffle": a.get("shuffle") == "1",
            "repeat": a.get("repeat", "0") != "0",
            "server": self._server(a),
        }
        if info["key"] and info["server"]:
            info.update(self._metadata(info["server"], info["key"]))
        self._last = info
        return info

    def _token(self):
        """Plexamp's own sign-in key, read from its settings on this machine."""
        try:
            raw = open(os.path.join(self.settings_dir, "%40Plexamp%3Auser%3Atoken")).read().strip()
            try:
                raw = json.loads(raw)
            except ValueError:
                pass
            return str(raw).strip()
        except OSError:
            return ""

    def _server_token(self, machine_id):
        """The access key Plexamp keeps for one particular Plex server."""
        if not machine_id:
            return ""
        try:
            raw = open(os.path.join(self.settings_dir, "%40Plexamp%3Aresources")).read()
            data = json.loads(raw)
        except (OSError, ValueError):
            return ""
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                ident = x.get("clientIdentifier") or x.get("machineIdentifier")
                if ident == machine_id and x.get("accessToken"):
                    return str(x["accessToken"])
                stack.extend(x.values())
            elif isinstance(x, list):
                stack.extend(x)
        return ""

    def _server(self, a):
        addr, port = a.get("address"), a.get("port")
        if not addr or not port:
            return None
        bases = [f"{a.get('protocol', 'http')}://{addr}:{port}"]
        m = re.match(r"^(\d+)-(\d+)-(\d+)-(\d+)\.", addr)   # 192-168-1-118.xxxx.plex.direct
        if m:
            bases.append(f"http://{'.'.join(m.groups())}:{port}")
        return {"bases": bases, "base": self._good_base.get(addr, bases[0]), "addr": addr,
                "token": a.get("token") or self._server_token(a.get("machineIdentifier")) or self._token()}

    def _fetch(self, server, path, timeout=3):
        """GET from the Plex server, trying its secure name, then its local address."""
        q = ("&" if "?" in path else "?") + urllib.parse.urlencode({"X-Plex-Token": server["token"]})
        order = [server["base"]] + [b for b in server["bases"] if b != server["base"]]
        err = None
        for b in order:
            try:
                data = _get(f"{b}{path}{q}", timeout=timeout)
                self._good_base[server["addr"]] = b
                server["base"] = b
                return data
            except Exception as e:
                err = e
        raise err

    def _metadata(self, server, key):
        if key in self._meta:
            return self._meta[key]
        if time.time() < self._retry.get(key, 0):
            return {}
        meta = {}
        try:
            root = ET.fromstring(self._fetch(server, key))
            tr = root.find("Track")
            if tr is not None:
                meta = {
                    "title": tr.get("title", ""),
                    "artist": tr.get("originalTitle") or tr.get("grandparentTitle", ""),
                    "album": tr.get("parentTitle", ""),
                    "thumb": tr.get("parentThumb") or tr.get("thumb") or tr.get("grandparentThumb"),
                }
                st = tr.find(".//Stream[@streamType='2']")
                if st is not None and st.get("samplingRate"):
                    meta["format"] = {"rate": int(st.get("samplingRate")),
                                      "bits": int(st.get("bitDepth", 16) or 16),
                                      "codec": st.get("codec", "")}
        except Exception:
            pass
        if len(self._meta) > 200:
            self._meta.clear()
        if meta:
            self._meta[key] = meta
        else:
            self._retry[key] = time.time() + 30
        return meta

    def last(self):
        return self._last

    def art(self):
        """Album art bytes for the current track, or None."""
        info = self._last
        if not info.get("thumb") or not info.get("server"):
            return None
        q = urllib.parse.urlencode({"width": 600, "height": 600, "minSize": 1, "url": info["thumb"]})
        try:
            return self._fetch(info["server"], f"/photo/:/transcode?{q}", timeout=4)
        except Exception:
            try:
                return self._fetch(info["server"], info["thumb"], timeout=4)
            except Exception:
                return None

    def playing(self):
        return self._last.get("state") in ("playing", "buffering")

    # -- control ------------------------------------------------------------
    def command(self, name, **params):
        """name: play, pause, stop, skipNext, skipPrevious, seekTo (offset=ms)."""
        q = urllib.parse.urlencode({"type": "music", "commandID": next(self._ids), **params})
        try:
            _get(f"{self.base}/player/playback/{name}?{q}")
            if name in ("pause", "stop"):
                self._last = {**self._last, "state": "paused" if name == "pause" else "stopped"}
            elif name == "play":
                self._last = {**self._last, "state": "playing"}
            return True
        except Exception:
            return False
