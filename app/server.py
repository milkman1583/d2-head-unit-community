"""Head unit backend: serves the touch interface and its API.

Run for development:  ./run-dev.sh   (then open http://localhost:8080)
"""
import asyncio
import json
import os
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from cameras import Cameras
from music import Music
from radio import Radio
from plexamp import Plexamp
from focus import Focus
from engine import Engine
from power import Power
from drive import Drive
from switches import Switches
from updates import Updates
import carplay

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"


CONFIG_PATH = Path(os.environ.get("HEADUNIT_CONFIG", ROOT / "config.json"))


def load_config():
    path = CONFIG_PATH
    if not path.exists():
        path = ROOT / "config.example.json"
    with open(path) as f:
        return json.load(f)


CONFIG = load_config()
music = Music(CONFIG.get("mpd", {}).get("host", "localhost"),
              CONFIG.get("mpd", {}).get("port", 6600))
cameras = Cameras(CONFIG.get("cameras", []))
radio = Radio(os.path.expanduser("~/.local/share/headunit"),
              output=CONFIG.get("radio", {}).get("output", "default"),
              gain=CONFIG.get("radio", {}).get("gain", "auto"), music=music)
plexamp = Plexamp(CONFIG.get("plexamp", {}).get("url", "http://localhost:32500"))
focus = Focus(music, radio, plexamp, CONFIG.get("music_dir", "~/Music"))
engine = Engine(CONFIG.get("engine", {}).get("port"))
drive = Drive(engine, lambda: CONFIG)
switches = Switches(lambda: CONFIG)
power = Power(focus, CONFIG.get("power", {}).get("sleep_command", ["systemctl", "suspend"]))
power.on_key_off.append(switches.all_off)
updates = Updates(ROOT, drive)

DEFAULT_APPS = [
    {"id": "plexamp", "name": "Plexamp", "url": "http://localhost:32500/", "pauses_music": False},
    {"id": "plex", "name": "Plex", "url": "https://app.plex.tv/desktop/", "video": True},
    {"id": "youtube", "name": "YouTube", "url": "https://www.youtube.com/", "video": True},
    {"id": "teams", "name": "Teams", "url": "https://teams.microsoft.com/", "video": True},
    {"id": "homeassistant", "name": "Home Assistant", "url": "http://homeassistant.local:8123/", "pauses_music": False},
    {"id": "netflix", "name": "Netflix", "url": "https://www.netflix.com/", "video": True},
]

app = FastAPI(title="Head unit")


@app.middleware("http")
async def no_stale_files(request: Request, call_next):
    """Make the screen always pick up edited files instead of old cached copies."""
    response = await call_next(request)
    if request.url.path.startswith("/static/") or request.url.path == "/":
        response.headers["Cache-Control"] = "no-cache"
    return response


# --- interface ---------------------------------------------------------------
@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


BOOT_DEFAULTS = {"style": "grille", "emblem": "emblem.png", "remove_white_edges": True,
                 "min_seconds": 2.6}
EMBLEM_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".webp": "image/webp", ".gif": "image/gif", ".svg": "image/svg+xml"}


def boot_config():
    return {**BOOT_DEFAULTS, **CONFIG.get("boot", {})}


def emblem_path():
    """The owner's emblem image, a plain file name in the project folder."""
    name = str(boot_config().get("emblem") or "")
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    path = ROOT / name
    if path.suffix.lower() in EMBLEM_TYPES and path.is_file():
        return path
    # Nothing uploaded yet: use an emblem.png that came with the owner's own copy.
    fallback = ROOT / "emblem.png"
    return fallback if fallback.is_file() else None


@app.get("/api/config")
def ui_config():
    boot = boot_config()
    boot["has_emblem"] = emblem_path() is not None
    return {"ui": CONFIG.get("ui", {}), "name": CONFIG.get("name", "Head Unit"), "boot": boot}


# --- settings (the Settings screen writes config.json) -------------------------
def save_config(changes):
    """Merge changes into config.json (one level deep) and apply them right away."""
    try:
        current = json.loads(CONFIG_PATH.read_text()) if CONFIG_PATH.exists() else dict(CONFIG)
    except (OSError, ValueError):
        current = dict(CONFIG)
    for k, v in changes.items():
        if isinstance(v, dict) and isinstance(current.get(k), dict):
            current[k] = {**current[k], **v}
        else:
            current[k] = v
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(current, indent=2))
    tmp.replace(CONFIG_PATH)
    CONFIG.clear()
    CONFIG.update(current)


def ha_url():
    for a in app_list():
        if a.get("id") == "homeassistant":
            return a.get("url", "")
    return ""


@app.get("/api/settings")
def settings_get():
    return {"name": CONFIG.get("name", "Head Unit"), "video_lock": drive.video_lock_on(),
            "homeassistant_url": ha_url(), "has_emblem": emblem_path() is not None}


class SettingsIn(BaseModel):
    name: str | None = None
    video_lock: bool | None = None
    homeassistant_url: str | None = None


@app.post("/api/settings")
def settings_set(body: SettingsIn):
    changes = {}
    if body.name is not None:
        name = body.name.strip()[:24]
        if not name:
            raise HTTPException(400, "The name can't be empty")
        changes["name"] = name
    if body.video_lock is not None:
        changes["video_lock"] = body.video_lock
    if body.homeassistant_url is not None:
        url = body.homeassistant_url.strip()
        if url and not url.startswith(("http://", "https://")):
            url = "http://" + url
        apps = [dict(a) for a in CONFIG.get("apps", DEFAULT_APPS)]
        for a in apps:
            if a.get("id") == "homeassistant":
                a["url"] = url or "http://homeassistant.local:8123/"
        changes["apps"] = apps
    if changes:
        save_config(changes)
    return settings_get()


@app.post("/api/settings/emblem")
async def settings_emblem(request: Request):
    """Upload the startup emblem: the raw image file as the request body."""
    kind = (request.headers.get("content-type") or "").split(";")[0].strip()
    ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}.get(kind)
    if not ext:
        raise HTTPException(415, "Use a PNG, JPG, WebP or GIF picture")
    data = await request.body()
    if not data or len(data) > 5_000_000:
        raise HTTPException(413, "The picture must be under 5 MB")
    name = "emblem-custom" + ext          # never overwrites a file that came with the project
    for old in ROOT.glob("emblem-custom.*"):
        try:
            old.unlink()
        except OSError:
            pass
    (ROOT / name).write_bytes(data)
    save_config({"boot": {"emblem": name}})
    return settings_get()


@app.delete("/api/settings/emblem")
def settings_emblem_remove():
    save_config({"boot": {"emblem": ""}})
    return settings_get()


@app.get("/api/emblem")
def emblem():
    path = emblem_path()
    if not path:
        raise HTTPException(404, "No emblem image in the project folder")
    return FileResponse(path, media_type=EMBLEM_TYPES[path.suffix.lower()],
                        headers={"Cache-Control": "no-cache"})


# --- music -------------------------------------------------------------------
@app.get("/api/status")
def status():
    return focus.status()


@app.post("/api/player/{action}")
def player(action: str):
    try:
        focus.action(action)
    except ValueError:
        raise HTTPException(404, "unknown action")
    return focus.status()


class Seek(BaseModel):
    seconds: float


@app.post("/api/seek")
def seek(body: Seek):
    focus.seek(body.seconds)
    return {"ok": True}


@app.get("/api/library/artists")
def artists():
    return music.artists()


@app.get("/api/library/albums")
def albums(artist: str):
    return music.albums(artist)


@app.get("/api/library/tracks")
def tracks(artist: str, album: str):
    return music.tracks(artist, album)


class PlayAlbum(BaseModel):
    artist: str
    album: str
    start: int = 0


@app.post("/api/library/play")
def play_album(body: PlayAlbum):
    focus.claim("library")
    music.play_album(body.artist, body.album, body.start)
    return {"ok": True}


@app.get("/api/queue")
def queue():
    return music.queue()


@app.post("/api/queue/play/{pos}")
def queue_play(pos: int):
    focus.claim("library")
    music.play_pos(pos)
    return {"ok": True}


@app.post("/api/library/update")
def update_library():
    music.update()
    return {"ok": True}


@app.get("/api/art")
def art(file: str):
    data = music.art(file)
    if not data:
        raise HTTPException(404)
    body, mime = data
    return Response(body, media_type=mime, headers={"Cache-Control": "max-age=86400"})


# --- climate -----------------------------------------------------------------
# Mirrors the A/C kit's two knobs. Nothing is wired to the kit yet: this keeps the
# setting so the screen remembers it. The hardware link (relays for the fan,
# a digital resistor for temperature) plugs in here later.
CLIMATE = {"temp": 35, "fan": 2}


class Climate(BaseModel):
    temp: int | None = None   # 0 = full cold, 100 = full hot
    fan: int | None = None    # 0 = off, 1-4


@app.get("/api/climate")
def climate_get():
    return CLIMATE


@app.post("/api/climate")
def climate_set(body: Climate):
    if body.temp is not None:
        CLIMATE["temp"] = max(0, min(100, body.temp))
    if body.fan is not None:
        CLIMATE["fan"] = max(0, min(4, body.fan))
    return CLIMATE


# --- radio -------------------------------------------------------------------
@app.get("/api/radio")
def radio_status():
    return radio.status()


class Tune(BaseModel):
    freq: float


@app.post("/api/radio/tune")
def radio_tune(body: Tune):
    return radio.tune(body.freq)


@app.post("/api/radio/play")
def radio_play():
    focus.claim("radio")
    return radio.play()


@app.post("/api/radio/stop")
def radio_stop():
    return radio.stop()


class Preset(BaseModel):
    slot: int
    freq: float | None = None


@app.post("/api/radio/preset")
def radio_preset(body: Preset):
    return radio.set_preset(body.slot, body.freq)


# --- apps and CarPlay --------------------------------------------------------
VIDEO_IDS = {"plex", "youtube", "teams", "netflix"}


def app_list():
    """Configured app tiles; known video apps are marked even in older settings files."""
    out = []
    for a in CONFIG.get("apps", DEFAULT_APPS):
        a = dict(a)
        a.setdefault("video", a.get("id") in VIDEO_IDS)
        out.append(a)
    return out


def video_hosts():
    import urllib.parse
    return sorted({urllib.parse.urlparse(a["url"]).hostname or "" for a in app_list() if a.get("video")} - {""})


@app.get("/api/apps")
def apps():
    return {"apps": app_list(), "carplay": carplay.status(CONFIG.get("carplay", {})),
            "drive": drive.status(video_hosts())}


@app.get("/api/drive")
def drive_status():
    return drive.status(video_hosts())


@app.get("/api/apps/reach")
def app_reach(url: str):
    """Can the head unit reach this app's address right now? (2.5 s limit)"""
    import socket
    import urllib.parse
    u = urllib.parse.urlparse(url)
    host = u.hostname or ""
    port = u.port or (443 if u.scheme == "https" else 80)
    try:
        socket.getaddrinfo(host, port)
    except OSError:
        return {"ok": False, "why": f"Can't find {host}. Check the address, or the internet connection."}
    try:
        with socket.create_connection((host, port), timeout=2.5):
            pass
    except OSError:
        return {"ok": False, "why": f"{host} isn't answering. Is it switched on and on this network?"}
    return {"ok": True}


@app.post("/api/carplay/launch")
def carplay_launch():
    r = carplay.launch(CONFIG.get("carplay", {}))
    if r.get("ok"):
        focus.claim("carplay")
    return r


# --- one source at a time ----------------------------------------------------
class OpenApp(BaseModel):
    name: str


@app.post("/api/focus/app")
def focus_app(body: OpenApp):
    """A web app (YouTube, Netflix...) is about to open full screen: quiet everything else."""
    focus.claim("app", body.name)
    return {"ok": True}


@app.post("/api/focus/home")
def focus_home():
    focus.home()
    return {"ok": True}


@app.get("/api/plexamp/art")
def plexamp_art(k: str = ""):
    data = plexamp.art()
    if not data:
        raise HTTPException(404, "no art")
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "max-age=3600"})


# --- key off / key on ----------------------------------------------------------
@app.get("/api/power")
def power_status():
    return power.status()


@app.post("/api/power/key-off")
def power_key_off(test: bool = False):
    return power.key_off(test)


@app.post("/api/power/key-on")
def power_key_on():
    return power.key_on()


# --- software updates (Settings) -----------------------------------------------
@app.get("/api/updates")
def updates_status():
    return updates.status()


@app.post("/api/updates/check")
def updates_check():
    return updates.check()


@app.post("/api/updates/install")
def updates_install():
    return updates.install()


@app.post("/api/updates/previous")
def updates_previous():
    prev = updates.last_result().get("previous")
    if not prev:
        return {"ok": False, "message": "There's no earlier version to go back to yet."}
    return updates.install(to=prev)


# --- switches: lights and exhaust valve ------------------------------------------
@app.get("/api/switches")
def switches_status():
    return switches.status()


class SwitchSet(BaseModel):
    state: str


@app.post("/api/switches/{sid}")
def switches_set(sid: str, body: SwitchSet):
    try:
        return switches.set(sid, body.state)
    except KeyError:
        raise HTTPException(404, "No such switch")
    except ValueError:
        raise HTTPException(400, "Unknown position")
    except Exception as e:
        raise HTTPException(503, f"The relay board didn't answer: {e}")


# --- engine (OBD-II) ----------------------------------------------------------
@app.get("/api/engine")
def engine_status():
    return engine.status()


@app.get("/api/engine/codes")
def engine_codes():
    return engine.codes()


@app.post("/api/engine/codes/clear")
def engine_clear():
    return engine.clear_codes()


# --- cameras -----------------------------------------------------------------
@app.get("/api/cameras")
def camera_list():
    return cameras.list()


@app.get("/api/cameras/{cam_id}/stream")
async def camera_stream(cam_id: str, request: Request):
    cam = cameras.get(cam_id)
    if not cam:
        raise HTTPException(404)

    async def frames():
        cam.add_viewer()
        last = -1
        started = time.time()
        try:
            while not await request.is_disconnected():
                if cam.frame is not None and cam.frame_no != last:
                    last = cam.frame_no
                    f = cam.frame
                    yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                           + str(len(f)).encode() + b"\r\n\r\n" + f + b"\r\n")
                elif cam.error and time.time() - started > 2:
                    break
                await asyncio.sleep(0.01)
        finally:
            cam.remove_viewer()

    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame",
                             headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
