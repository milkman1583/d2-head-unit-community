"""Music control through MPD (Music Player Daemon).

MPD does the actual playback: gapless, no resampling when configured for
bit-perfect output, and it runs the same in the VM and on the Pi.
"""
import glob
import os
import threading

from mpd import MPDClient, CommandError


class Music:
    def __init__(self, host="localhost", port=6600):
        self.host = host
        self.port = port
        self._client = None
        self._lock = threading.Lock()
        self._art_cache = {}

    # --- connection -------------------------------------------------------
    def _connect(self):
        c = MPDClient()
        c.timeout = 5
        c.idletimeout = None
        c.connect(self.host, self.port)
        return c

    def call(self, name, *args):
        """Run one MPD command, reconnecting once if the connection dropped."""
        with self._lock:
            for attempt in (1, 2):
                try:
                    if self._client is None:
                        self._client = self._connect()
                    return getattr(self._client, name)(*args)
                except CommandError:
                    raise
                except Exception:
                    try:
                        if self._client:
                            self._client.disconnect()
                    except Exception:
                        pass
                    self._client = None
                    if attempt == 2:
                        raise

    # --- status -----------------------------------------------------------
    def status(self):
        try:
            st = self.call("status")
            song = self.call("currentsong")
        except Exception as e:
            return {"connected": False, "error": f"Can't reach MPD: {e}"}

        source = parse_audio_format(st.get("audio"))
        output = read_alsa_output()
        return {
            "connected": True,
            "state": st.get("state", "stop"),
            "elapsed": float(st.get("elapsed", 0) or 0),
            "duration": float(st.get("duration", song.get("duration", 0)) or 0),
            "position": int(st.get("song", -1)) if "song" in st else -1,
            "queue_length": int(st.get("playlistlength", 0)),
            "bitrate_kbps": int(st.get("bitrate", 0) or 0),
            "random": st.get("random") == "1",
            "repeat": st.get("repeat") == "1",
            "updating": "updating_db" in st,
            "song": {
                "file": song.get("file"),
                "title": first(song.get("title")) or base_title(song.get("file")),
                "artist": first(song.get("artist")) or first(song.get("albumartist")) or "",
                "album": first(song.get("album")) or "",
                "track": first(song.get("track")) or "",
            } if song else None,
            "source_format": source,
            "output_format": output,
            "bit_perfect": is_bit_perfect(source, output),
        }

    # --- transport --------------------------------------------------------
    def action(self, name):
        st = self.call("status").get("state")
        if name == "toggle":
            if st == "play":
                self.call("pause", 1)
            elif st == "pause":
                self.call("pause", 0)
            else:
                self.call("play")
        elif name == "next":
            self.call("next")
        elif name == "prev":
            # Like a car stereo: restart the track if more than 3 s in.
            elapsed = float(self.call("status").get("elapsed", 0) or 0)
            if elapsed > 3:
                self.call("seekcur", 0)
            else:
                self.call("previous")
        elif name == "stop":
            self.call("stop")
        elif name == "random":
            self.call("random", 0 if self.call("status").get("random") == "1" else 1)
        elif name == "repeat":
            self.call("repeat", 0 if self.call("status").get("repeat") == "1" else 1)
        else:
            raise ValueError(name)

    def seek(self, seconds):
        self.call("seekcur", f"{max(0.0, float(seconds)):.1f}")

    # --- library ----------------------------------------------------------
    def artists(self):
        rows = self.call("list", "albumartist")
        names = sorted({r.get("albumartist", "") for r in rows if r.get("albumartist")},
                       key=sort_key)
        if not names:  # files without an album-artist tag
            rows = self.call("list", "artist")
            names = sorted({r.get("artist", "") for r in rows if r.get("artist")}, key=sort_key)
        return names

    def _artist_tag(self, artist):
        found = self.call("find", "albumartist", artist, "window", "0:1")
        return "albumartist" if found else "artist"

    def albums(self, artist):
        tag = self._artist_tag(artist)
        songs = self.call("find", tag, artist)
        albums = {}
        for s in songs:
            name = first(s.get("album")) or "(no album)"
            a = albums.setdefault(name, {"album": name, "year": "", "art_file": s.get("file"),
                                         "tracks": 0})
            a["tracks"] += 1
            a["year"] = a["year"] or (first(s.get("date")) or "")[:4]
        return sorted(albums.values(), key=lambda a: (a["year"] or "9999", sort_key(a["album"])))

    def tracks(self, artist, album):
        tag = self._artist_tag(artist)
        songs = self.call("find", tag, artist, "album", album)
        out = []
        for s in songs:
            out.append({
                "file": s.get("file"),
                "title": first(s.get("title")) or base_title(s.get("file")),
                "track": num(first(s.get("track"))),
                "disc": num(first(s.get("disc"))) or 1,
                "duration": float(s.get("duration", 0) or 0),
            })
        out.sort(key=lambda t: (t["disc"], t["track"], t["file"] or ""))
        return out

    def play_album(self, artist, album, start=0):
        tracks = self.tracks(artist, album)
        self.call("clear")
        for t in tracks:
            self.call("add", t["file"])
        if tracks:
            self.call("play", max(0, min(int(start), len(tracks) - 1)))

    def queue(self):
        return [{"pos": int(s.get("pos", i)),
                 "title": first(s.get("title")) or base_title(s.get("file")),
                 "artist": first(s.get("artist")) or "",
                 "duration": float(s.get("duration", 0) or 0)}
                for i, s in enumerate(self.call("playlistinfo"))]

    def play_pos(self, pos):
        self.call("play", int(pos))

    def update(self):
        self.call("update")

    def art(self, file):
        if file in self._art_cache:
            return self._art_cache[file]
        data = None
        for cmd in ("readpicture", "albumart"):
            try:
                r = self.call(cmd, file)
                if r and r.get("binary"):
                    data = (r["binary"], r.get("type", "image/jpeg"))
                    break
            except Exception:
                continue
        if len(self._art_cache) > 300:
            self._art_cache.clear()
        self._art_cache[file] = data
        return data


# --- helpers ---------------------------------------------------------------
def first(v):
    if isinstance(v, list):
        return v[0] if v else None
    return v


def num(v):
    try:
        return int(str(v).split("/")[0])
    except (TypeError, ValueError):
        return 0


def base_title(path):
    if not path:
        return ""
    return os.path.splitext(os.path.basename(path))[0]


def sort_key(s):
    s = (s or "").lower()
    return s[4:] if s.startswith("the ") else s


def parse_audio_format(fmt):
    """MPD reports the decoded format as 'rate:bits:channels', e.g. 44100:16:2."""
    if not fmt:
        return None
    parts = fmt.split(":")
    if len(parts) != 3:
        return None
    rate, bits, ch = parts
    try:
        return {"rate": int(rate), "bits": int(bits) if bits.isdigit() else bits,
                "channels": int(ch)}
    except ValueError:
        return None


def read_alsa_output():
    """What the sound card is actually running at, straight from the kernel.

    On the Pi with the HiFiBerry Digi2 Pro this is the real S/PDIF format,
    so you can see whether anything resampled the music on the way out.
    """
    for path in sorted(glob.glob("/proc/asound/card*/pcm*p/sub*/hw_params")):
        try:
            text = open(path).read()
        except OSError:
            continue
        if text.strip() == "closed":
            continue
        info = {}
        for line in text.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                info[k.strip()] = v.strip()
        card_dir = path.split("/pcm")[0]
        try:
            card_name = open(os.path.join(card_dir, "id")).read().strip()
        except OSError:
            card_name = os.path.basename(card_dir)
        fmt = info.get("format", "")
        bits = 0
        for b in (32, 24, 16, 8):
            if str(b) in fmt:
                bits = b
                break
        rate = info.get("rate", "0").split()[0]
        return {"card": card_name, "format": fmt, "bits": bits,
                "rate": int(rate) if rate.isdigit() else 0,
                "channels": int(info.get("channels", "0") or 0)}
    return None


def is_bit_perfect(source, output):
    if not source or not output or not isinstance(source.get("bits"), int):
        return None  # can't tell (e.g. inside the VM, or nothing playing)
    return (source["rate"] == output["rate"]
            and output["bits"] >= source["bits"]
            and source["channels"] == output["channels"])
