"""Camera feeds as MJPEG streams the browser can show directly.

Each camera gets one ffmpeg process, started when someone opens the camera
page and stopped a few seconds after the last viewer leaves, so cameras cost
nothing while you're on the music screen.

Source types (set in config.json):
  "test:bars" / "test:pattern"  built-in test picture (for the VM)
  "/dev/video0"                  USB camera or USB video capture adapter
  "rtsp://..."                   IP camera
  "file:/path/clip.mp4"          a recorded clip, looped
"""
import subprocess
import threading
import time

SOI = b"\xff\xd8"
EOI = b"\xff\xd9"


def ffmpeg_input(source):
    if source.startswith("test:"):
        kind = source[5:]
        pattern = "smptehdbars" if kind == "bars" else "testsrc2"
        return ["-re", "-f", "lavfi", "-i", f"{pattern}=size=1280x720:rate=30"]
    if source.startswith("/dev/video"):
        return ["-f", "v4l2", "-framerate", "30", "-i", source]
    if source.startswith("rtsp://"):
        return ["-rtsp_transport", "tcp", "-fflags", "nobuffer", "-flags", "low_delay",
                "-i", source]
    if source.startswith("file:"):
        return ["-re", "-stream_loop", "-1", "-i", source[5:]]
    raise ValueError(f"Unknown camera source: {source}")


class CameraStream:
    def __init__(self, cam_id, name, source, width=960, fps=20, mirror=False):
        self.id = cam_id
        self.name = name
        self.source = source
        self.width = width
        self.fps = fps
        self.mirror = mirror  # rear cameras are usually shown mirrored
        self.frame = None
        self.frame_no = 0
        self.error = None
        self._proc = None
        self._viewers = 0
        self._last_viewer = 0.0
        self._lock = threading.Lock()

    # viewers -------------------------------------------------------------
    def add_viewer(self):
        with self._lock:
            self._viewers += 1
            if self._proc is None or self._proc.poll() is not None:
                self._start()

    def remove_viewer(self):
        with self._lock:
            self._viewers = max(0, self._viewers - 1)
            self._last_viewer = time.time()

    def reap_if_idle(self, idle_seconds=5):
        with self._lock:
            if (self._viewers == 0 and self._proc and self._proc.poll() is None
                    and time.time() - self._last_viewer > idle_seconds):
                self._proc.terminate()
                self._proc = None
                self.frame = None

    # ffmpeg ---------------------------------------------------------------
    def _start(self):
        vf = f"scale={self.width}:-2,fps={self.fps}"
        if self.mirror:
            vf = "hflip," + vf
        cmd = (["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"]
               + ffmpeg_input(self.source)
               + ["-an", "-vf", vf, "-c:v", "mjpeg", "-q:v", "5",
                  "-f", "image2pipe", "pipe:1"])
        self.error = None
        try:
            self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                          stderr=subprocess.PIPE, bufsize=0)
        except FileNotFoundError:
            self.error = "ffmpeg is not installed"
            return
        threading.Thread(target=self._read, args=(self._proc,), daemon=True).start()

    def _read(self, proc):
        buf = b""
        while True:
            chunk = proc.stdout.read(65536)
            if not chunk:
                break
            buf += chunk
            while True:
                start = buf.find(SOI)
                end = buf.find(EOI, start + 2)
                if start < 0 or end < 0:
                    break
                self.frame = buf[start:end + 2]
                self.frame_no += 1
                buf = buf[end + 2:]
            if len(buf) > 8_000_000:
                buf = b""
        err = proc.stderr.read().decode(errors="replace").strip()
        if proc is self._proc or self._proc is None:
            self.error = err.splitlines()[-1] if err else None

    def info(self):
        return {"id": self.id, "name": self.name, "source": self.source,
                "running": bool(self._proc and self._proc.poll() is None),
                "error": self.error}


class Cameras:
    def __init__(self, configs):
        self.streams = {}
        for c in configs:
            s = CameraStream(c["id"], c.get("name", c["id"]), c["source"],
                             width=c.get("width", 960), fps=c.get("fps", 20),
                             mirror=c.get("mirror", False))
            self.streams[s.id] = s
        threading.Thread(target=self._reaper, daemon=True).start()

    def _reaper(self):
        while True:
            time.sleep(2)
            for s in self.streams.values():
                s.reap_if_idle()

    def list(self):
        return [s.info() for s in self.streams.values()]

    def get(self, cam_id):
        return self.streams.get(cam_id)
