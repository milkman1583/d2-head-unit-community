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
EXT="$(cd "$(dirname "$0")" && pwd)/kiosk-extension"
exec "$BROWSER" --kiosk "$URL" \
  --noerrdialogs --disable-infobars --no-first-run --password-store=basic \
  --overscroll-history-navigation=0 --disable-pinch --touch-events=enabled \
  --check-for-update-interval=31536000 \
  --load-extension="$EXT" --disable-features=Translate,DisableLoadExtensionCommandLineSwitch \
  --autoplay-policy=no-user-gesture-required \
  --user-data-dir="$HOME/.local/share/headunit/browser"
