# CLAUDE.md: working on the D2 Head Unit

You're helping a truck owner customize a touchscreen head unit for a classic truck
(originally a 1937 International D2 pickup). The owner is usually not a programmer:
explain in plain words, make the change yourself, test it, and tell them what to
look at. Read SAFETY.md once; its rules apply to everything you add.

## How it fits together

- **Back end:** Python 3, FastAPI + uvicorn, in `app/`. `server.py` holds every HTTP
  endpoint and creates the subsystems:
  - `music.py`: MPD (Music Player Daemon) control. MPD does the playback.
  - `radio.py`: FM through an RTL-SDR stick (`rtl_fm | aplay`); demo mode without one.
  - `plexamp.py`: Plexamp headless on port 32500 (timeline polling, playback commands;
    track details come from the Plex server using the key Plexamp keeps in its settings).
  - `focus.py`: **one source at a time**. Whatever started last wins; others pause.
    Every new audio source must go through `focus.claim()`.
  - `engine.py`: OBD-II through an ELM327/OBDLink adapter (python-OBD); demo values
    without one. The original truck's PCM is a GM P01 on Class 2 (J1850 VPW), which is
    slow, so fast values are polled every pass and slow ones every fourth.
  - `drive.py`: **video only in Park** (see Safety rules below).
  - `power.py`: key off → quiet all sources → goodbye animation → sleep; key on → startup.
  - `switches.py`: lights and exhaust valve through the ESP32 relay board
    (`firmware/relay-board/relay-board.ino`, line commands over USB serial, 10 s
    watchdog). `ports.py` keeps it and the OBD reader off each other's serial ports.
  - `updates.py` + `tools/update.sh`: Settings → Check for updates (git fetch; install
    runs outside the service, restarts it, rolls back if it doesn't answer in 60 s).
  - `cameras.py` (ffmpeg → MJPEG), `carplay.py` (Carlinkit dongle + LIVI app).
- **Front end:** plain HTML/CSS/JavaScript in `app/static/`, no build step.
  `index.html` has one `<section class="view">` per screen; `app.js` switches views with
  `showView(name)` (later features wrap it to hook in). Styles and design tokens are at
  the top of `app.css`.
- **Kiosk:** `tools/kiosk.sh` starts Chromium full screen with the extension in
  `tools/kiosk-extension/`, which adds the chrome Home button to app pages, returns to
  the head unit when a page fails to load, closes video apps when video is locked, and
  hides Home Assistant's sidebar.
- **Settings:** `config.json` (not in git; made from `config.example.json`). The
  Settings screen writes it through `/api/settings`; anything else can be edited by hand.
  See docs/CONFIG.md.
- **Install:** `setup.sh --target pc|vm|pi` sets up MPD, a Python venv in
  `~/.local/share/headunit/venv`, the `headunit` user service and the kiosk autostart.

## Style rules (keep the truck's look)

- Gloss black surfaces, chrome bezels (`.bezel` > `.well`), Art Deco grille ribs.
- Accent colour is **blue** (`--needle`). **Red (`--hot`) is only for warnings**: hot
  side of the climate dial, redline on gauges, fault lamps, rear-camera guide lines.
- Font: Josefin Sans (bundled). Large touch targets: at least 72 px, main controls ~112 px.
- Screen is 1280×720 landscape; top bar 48 px, dock 96 px.
- Plain-language labels ("Water °F", "Fuel trim, left bank"), never codes or jargon.
- No text input without the built-in touch keyboard (there's no physical keyboard
  in a truck). See the Settings screen for the pattern.

## Safety rules (do not weaken these)

- **Video only in Park stays on by default.** New video-capable apps get `"video": true`
  so the lock covers them. Only the owner may turn the lock off, in Settings, after the
  confirmation. Don't add other ways around it, and don't change the default.
- Unknown vehicle state counts as **not parked**.
- Never write to the engine computer except Clear codes, behind a confirmation.
- Never put headlights, brake lights, turn signals or other driving-critical loads on
  the relay board. A valve's two relays must never be on together.
- A change must still start cleanly: a version that doesn't answer on /api/status
  within 60 s is rolled back by the updater.
- Power features (sleep, relays) must fail safe: if something isn't answering, leave
  outputs off.
- Keep the control API on `127.0.0.1`.
- Don't put anyone's passwords, keys, emblems or personal addresses in the repository.

## Testing changes

- **On a computer without the truck:** `bash run-dev.sh` in `app/`'s parent runs the back
  end with auto-reload; open http://localhost:8080. Radio, engine and CarPlay run in demo
  mode. A test library: `bash tools/make-test-music.sh`.
- **In the VirtualBox VM** (see README): after changing files in the shared folder, run
  `bash /media/sf_pi-head-unit/tools/apply-update.sh` in the VM's terminal. It installs
  new Python packages, restarts the back end and reopens the kiosk.
- Check the JavaScript parses (`node --check app/static/app.js`) and Python imports.
- Screenshots: a headless Chromium (e.g. Playwright) at 1280×720 is a good check. Put
  `sessionStorage.setItem('d2-booted','1')` in an init script to skip the startup animation.
- Holding the clock for 3 seconds runs a test of the key-off goodbye.

## Working with the owner

- Ask what they want to see or do, not technical details.
- Make the change, test it, then say in a sentence or two what changed and how to try it.
- If a change needs hardware they don't have yet, build it with a demo mode so it can
  be tried in the VM.
- Wiring advice: always include fuse sizes and point to SAFETY.md.
