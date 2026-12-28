"""CarPlay through a Carlinkit USB dongle and the LIVI app (formerly pi-carplay).

LIVI runs as its own full-screen app. The head unit only checks whether the
dongle is plugged in and starts LIVI; its own Home button brings you back.
Set "carplay": {"app": "/home/you/LIVI.AppImage"} in config.json once LIVI is
installed.
"""
import glob
import os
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


def _app_path(cfg):
    path = os.path.expanduser(cfg.get("app", "~/LIVI.AppImage"))
    return path if os.path.isfile(path) else shutil.which("livi")


def status(cfg):
    return {"dongle": dongle_present(), "installed": bool(_app_path(cfg))}


def launch(cfg):
    st = status(cfg)
    if not st["dongle"]:
        return {**st, "ok": False, "message": "CarPlay dongle not connected"}
    path = _app_path(cfg)
    if not path:
        return {**st, "ok": False, "message": "LIVI is not installed yet (run tools/install-livi.sh)"}
    global _proc
    _proc = subprocess.Popen([path], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {**st, "ok": True, "message": "Starting CarPlay"}


def running():
    """True while the CarPlay app the head unit started is still open."""
    return _proc is not None and _proc.poll() is None
