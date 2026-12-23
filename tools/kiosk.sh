#!/usr/bin/env bash
# Opens the head unit interface full screen once the backend is up.
# Exit kiosk mode with Alt+F4 (keyboard) when you need the desktop.
URL="${HEADUNIT_URL:-http://localhost:8080}"
# GNOME only: skip the app overview at login so the startup screen shows (from next login).
bash "$(dirname "$0")/gnome-no-overview.sh" >/dev/null 2>&1
for _ in $(seq 1 60); do
  curl -fs -o /dev/null "$URL/api/config" && break
  sleep 0.5
done
BROWSER="$(command -v chromium || command -v chromium-browser)"
# The interface is laid out for 1280x720. On a smaller screen (e.g. a 7" 1024x600),
# shrink it to fit: scale = the smaller of width/1280 and height/720.
# Override with  "ui": {"scale": 0.8}  in config.json.
HU="$(cd "$(dirname "$0")/.." && pwd)"
SCALE="$(python3 - "$HU/config.json" <<'PY' 2>/dev/null
import glob, json, sys
try:
    s = json.load(open(sys.argv[1])).get("ui", {}).get("scale")
    if s: print(s); raise SystemExit
except (OSError, ValueError): pass
best = None
for st in glob.glob("/sys/class/drm/card*-*/status"):
    if open(st).read().strip() != "connected": continue
    modes = open(st.replace("status", "modes")).read().split()
    if modes:
        w, h = (int(x) for x in modes[0].split("x")[:2])
        best = min(1.0, w / 1280, h / 720)
        break
print(round(best, 3) if best else 1)
PY
)"
[ -n "$SCALE" ] || SCALE=1
EXT="$(cd "$(dirname "$0")" && pwd)/kiosk-extension"
exec "$BROWSER" --kiosk "$URL" \
  --noerrdialogs --disable-infobars --no-first-run --password-store=basic \
  --overscroll-history-navigation=0 --disable-pinch --touch-events=enabled \
  --check-for-update-interval=31536000 \
  --load-extension="$EXT" --disable-features=Translate,DisableLoadExtensionCommandLineSwitch \
  --autoplay-policy=no-user-gesture-required \
  --force-device-scale-factor="$SCALE" \
  --user-data-dir="$HOME/.local/share/headunit/browser"
