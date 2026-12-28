"""CarPlay through a Carlinkit USB dongle and the LIVI app (formerly pi-carplay).

LIVI runs as its own full-screen app. The head unit only checks whether the
dongle is plugged in and starts LIVI; its own Home button brings you back.
Set "carplay": {"app": "/home/you/LIVI.AppImage"} in config.json once LIVI is
installed.
"""
import glob
import os
from pathlib import Path
import shutil
import subprocess

_proc = None

# Carlinkit CPC200 series USB IDs
DONGLE_IDS = {("1314", "1520"), ("1314", "1521")}


def dongle_present():
    for dev in glob.glob("/sys/bus/usb/devices/*"):
        try:
            vid = open(os.path.join(dev, "idVendor")).read().strip().lower()
            pid = open(os.path.join(dev, "idProduct")).read().strip().lower()
        except OSError:
            continue
        if (vid, pid) in DONGLE_IDS:
            return True
    return False


LOG = Path(os.path.expanduser("~/.local/share/headunit/livi.log"))
_log = None


def _app_path(cfg):
    """LIVI's own installer puts it in ~/LIVI/; older installs used ~/LIVI.AppImage."""
    for p in ([cfg["app"]] if cfg.get("app") else []) + ["~/LIVI/LIVI.AppImage", "~/LIVI.AppImage"]:
        path = os.path.expanduser(p)
        if os.path.isfile(path):
            return path
    return shutil.which("livi")


def status(cfg):
    return {"dongle": dongle_present(), "installed": bool(_app_path(cfg))}


def launch(cfg):
    st = status(cfg)
    if not st["dongle"]:
        return {**st, "ok": False, "message": "CarPlay dongle not connected"}
    path = _app_path(cfg)
    if not path:
        return {**st, "ok": False, "message": "LIVI is not installed yet (run tools/install-livi.sh)"}
    global _proc, _log
    if running():
        return {**st, "ok": True, "message": "CarPlay is already open"}
    env = dict(os.environ)
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    if "WAYLAND_DISPLAY" not in env and os.path.exists(os.path.join(env["XDG_RUNTIME_DIR"], "wayland-0")):
        env["WAYLAND_DISPLAY"] = "wayland-0"
    env.setdefault("DISPLAY", ":0")
    # The head unit already runs inside a desktop that draws the screen, so LIVI runs as a
    # normal window instead of starting its own display program (which fails there).
    env["LIVI_NO_COMPOSITOR"] = "1"
    env.update({k: str(v) for k, v in (cfg.get("env") or {}).items()})
    if not (shutil.which("fusermount") or shutil.which("fusermount3")):
        env["APPIMAGE_EXTRACT_AND_RUN"] = "1"    # runs even without FUSE, just slower to start
    _log = LOG
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "w") as out:
        _proc = subprocess.Popen([path] + list(cfg.get("args", [])), start_new_session=True, env=env,
                                 stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    return {**st, "ok": True, "message": "Starting CarPlay"}


def check():
    """After starting: is CarPlay still open, or did it close, and why (last lines of its log)?"""
    if _proc is None:
        return {"state": "not started"}
    if _proc.poll() is None:
        return {"state": "running"}
    tail = ""
    try:
        lines = [l.strip() for l in LOG.read_text(errors="replace").splitlines() if l.strip()]
        # The lines that say what went wrong, not just the last ones.
        bad = [l for l in lines if any(w in l.lower() for w in
               ("error", "not installed", "closed", "failed", "not found", "denied", "panic"))]
        tail = " / ".join((bad or lines)[-3:])[:400]
    except OSError:
        pass
    return {"state": "closed", "code": _proc.returncode, "log": tail}


def running():
    """True while the CarPlay app the head unit started is still open."""
    return _proc is not None and _proc.poll() is None
