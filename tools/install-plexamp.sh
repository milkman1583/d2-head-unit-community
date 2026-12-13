#!/usr/bin/env bash
# Installs Plexamp headless (Plex's official player for devices without their
# own screen), links it to your Plex account, and starts it with the head unit.
# Its built-in interface opens from the Plexamp tile (http://localhost:32500).
#   bash /media/sf_pi-head-unit/tools/install-plexamp.sh
# Needs a Plex Pass. Asks for your password once (to install Node.js).
set -e
DIR="$HOME/plexamp"
TMP="$HOME/.local/share/headunit"
mkdir -p "$TMP"

echo "== Node.js (Plexamp needs version 20 or newer)"
if ! command -v node >/dev/null || [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 20 ]; then
  sudo apt-get update
  sudo apt-get install -y nodejs
fi
node --version

echo "== Downloading the latest Plexamp headless"
URL="$(curl -fsSL https://plexamp.plex.tv/headless/version.json | sed -n 's/.*"updateUrl" *: *"\([^"]*\)".*/\1/p')"
[ -n "$URL" ] || { echo "Couldn't find the download address. Check the internet connection."; exit 1; }
echo "$URL"
curl -fL "$URL" -o "$TMP/plexamp.tar.bz2"
rm -rf "$DIR.new" && mkdir -p "$DIR.new"
tar -xjf "$TMP/plexamp.tar.bz2" -C "$DIR.new" --strip-components=1
rm -rf "$DIR" && mv "$DIR.new" "$DIR"

if [ ! -d "$HOME/.local/share/Plexamp/Settings" ] || [ -z "$(ls -A "$HOME/.local/share/Plexamp/Settings" 2>/dev/null)" ]; then
  cat <<'MSG'

== Link Plexamp to your Plex account (one time)
 1. On your phone or PC, sign in at  https://plex.tv/claim  and copy the claim code.
 2. Paste it below when asked (it expires after 4 minutes).
 3. When asked for a player name, type a name such as  37 D2  and press Enter.
 4. Once it's linked, the installer carries on by itself.

MSG
  # Stop the first run once Plexamp has saved its account link (or after 15 minutes).
  SET="$HOME/.local/share/Plexamp/Settings"
  ( for _ in $(seq 1 450); do
      sleep 2
      if ls "$SET" 2>/dev/null | grep -qi token; then sleep 6; break; fi
    done
    pkill -f "$DIR/js/index.js" ) &
  node "$DIR/js/index.js" || true
  wait 2>/dev/null || true
  ls "$SET" 2>/dev/null | grep -qi token || { echo "Plexamp wasn't linked. Run this installer again with a fresh claim code."; exit 1; }
fi

echo "== Starting Plexamp with the head unit"
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/plexamp.service" <<EOF
[Unit]
Description=Plexamp headless
After=network-online.target sound.target

[Service]
ExecStart=$(command -v node) $DIR/js/index.js
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now plexamp.service
sleep 5
systemctl --user --no-pager status plexamp.service | head -4
echo "== Restarting the head unit"
HU="$(cd "$(dirname "$0")/.." && pwd)"
systemctl --user restart headunit.service || true
pkill -f "headunit/browser" 2>/dev/null || true; sleep 2
nohup bash "$HU/tools/kiosk.sh" >/dev/null 2>&1 &
echo
echo "Done. Open Apps > Plexamp on the head unit."
echo "On the Pi: in Plexamp's Settings > Playback, choose the Digi2 Pro as the audio output."
