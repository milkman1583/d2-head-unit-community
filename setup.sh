#!/usr/bin/env bash
# Installs the head unit on Debian 13 (mini PC or VirtualBox) or Raspberry Pi OS (Pi 5).
#
#   ./setup.sh --target pc --music ~/Music --audio-card D10s
#   ./setup.sh --target vm --music /media/sf_Music
#   ./setup.sh --target pi --music /mnt/music
#
# Options:
#   --target pc|vm|pi  pc: bit-perfect output to a USB audio device (e.g. USB-to-optical).
#                      vm: sound goes to the VM's speakers.
#                      pi: bit-perfect output to the HiFiBerry Digi2 Pro (optical).
#   --audio-card NAME  pc only: the USB audio device's card name, from  aplay -l
#                      (the word after "card N:"). Default: the first USB audio device.
#   --music DIR        folder with your music library (default ~/Music)
#   --no-kiosk         don't start the full-screen browser at login
# Safe to run again after changes.
set -euo pipefail

TARGET=vm
MUSIC="$HOME/Music"
KIOSK=1
CARD=""
while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --music) MUSIC="$2"; shift 2 ;;
    --audio-card) CARD="$2"; shift 2 ;;
    --no-kiosk) KIOSK=0; shift ;;
    -h|--help) sed -n '2,17p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1"; exit 1 ;;
  esac
done
case "$TARGET" in pc|vm|pi) ;; *) echo "--target must be pc, vm or pi"; exit 1 ;; esac
if [ "$(id -u)" = 0 ]; then echo "Run as your normal user (it uses sudo where needed)."; exit 1; fi

HERE="$(cd "$(dirname "$0")" && pwd)"
DATA="$HOME/.local/share/headunit"
VENV="$DATA/venv"   # kept outside the project folder: VirtualBox shared folders can't hold a venv
step() { printf '\n\033[1;33m== %s\033[0m\n' "$*"; }

step "Installing packages"
sudo apt-get update
sudo apt-get install -y mpd ffmpeg python3-venv alsa-utils curl rtl-sdr
if [ "$KIOSK" = 1 ]; then
  sudo apt-get install -y chromium || sudo apt-get install -y chromium-browser
fi

step "Python environment"
mkdir -p "$DATA"
python3 -m venv "$VENV"
"$VENV/bin/pip" install --upgrade pip -q
"$VENV/bin/pip" install -q -r "$HERE/requirements.txt"
[ -f "$HERE/config.json" ] || cp "$HERE/config.example.json" "$HERE/config.json"

step "Music player (MPD) for your user"
# Debian starts a system-wide MPD by default; run it as your user instead so it
# can read your music folder and use your sound session.
sudo systemctl disable --now mpd.service mpd.socket 2>/dev/null || true
mkdir -p "$HOME/.config/mpd" "$HOME/.local/share/mpd/playlists"

if [ "$TARGET" = pi ]; then
  OUTPUT='audio_output {
    type            "alsa"
    name            "Digi2 Pro optical"
    device          "hw:CARD=sndrpihifiberry,DEV=0"
    # Bit-perfect: volume stays on the DRC-205, and MPD never changes the
    # sample rate or bit depth on the way to the S/PDIF board. (Mono files
    # are still copied to both channels, which S/PDIF needs.)
    mixer_type      "none"
    auto_resample   "no"
    auto_format     "no"
}'
elif [ "$TARGET" = pc ]; then
  if [ -z "$CARD" ]; then
    CARD="$(ls /proc/asound/card*/usbid 2>/dev/null | head -1 | sed -E 's|.*/card([0-9]+)/.*|\1|')"
    [ -n "$CARD" ] && CARD="$(cat /proc/asound/card$CARD/id)"
  fi
  if [ -z "$CARD" ]; then
    echo "No USB audio device found yet: sound goes to the computer's normal output for now"
    echo "(e.g. the screen's speaker jack). Run setup again after plugging in the USB-to-optical adapter."
    OUTPUT='audio_output {
    type            "pulse"
    name            "Computer speakers"
}'
  else
  OUTPUT="audio_output {
    type            \"alsa\"
    name            \"$CARD\"
    device          \"hw:CARD=$CARD,DEV=0\"
    # Bit-perfect: volume stays on your DSP/amp controller, and MPD never
    # changes the sample rate or bit depth on the way to the USB device.
    mixer_type      \"none\"
    auto_resample   \"no\"
    auto_format     \"no\"
}"
  fi
else
  OUTPUT='audio_output {
    type            "pulse"
    name            "VM speakers"
}'
fi

cat > "$HOME/.config/mpd/mpd.conf" <<EOF
# Written by pi-head-unit/setup.sh ($TARGET). Re-run setup.sh to regenerate.
music_directory     "$MUSIC"
playlist_directory  "~/.local/share/mpd/playlists"
db_file             "~/.local/share/mpd/database"
state_file          "~/.local/share/mpd/state"
sticker_file        "~/.local/share/mpd/sticker.sql"
bind_to_address     "127.0.0.1"
port                "6600"
auto_update         "yes"
restore_paused      "yes"
replaygain          "off"
volume_normalization "no"

$OUTPUT
EOF

systemctl --user daemon-reload
systemctl --user enable mpd.service
systemctl --user restart mpd.service

step "Head unit service"
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/headunit.service" <<EOF
[Unit]
Description=Head unit backend
After=mpd.service
Wants=mpd.service
# Keep retrying at boot until the project folder (e.g. a VirtualBox shared folder) is mounted.
StartLimitIntervalSec=0

[Service]
WorkingDirectory=$HERE/app
Environment=HEADUNIT_CONFIG=$HERE/config.json
ExecStart=$VENV/bin/python -m uvicorn server:app --host 127.0.0.1 --port 8080
Restart=always
RestartSec=2

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable headunit.service
systemctl --user restart headunit.service
# Start your services at boot, even before anyone logs in.
sudo loginctl enable-linger "$USER"
# Let the head unit talk to USB/Bluetooth serial devices (the OBDLink adapter).
sudo usermod -aG dialout,audio "$USER"

if [ "$KIOSK" = 1 ]; then
  step "Full-screen interface at login"
  chmod +x "$HERE/tools/kiosk.sh" 2>/dev/null || true
  # A file made runnable here isn't a change by hand: keep updates from refusing.
  git -C "$HERE" config core.fileMode false 2>/dev/null || true
  if [ -d "$HOME/.config/labwc" ] || [ "$TARGET" = pi ]; then
    mkdir -p "$HOME/.config/labwc"
    touch "$HOME/.config/labwc/autostart"
    grep -q "tools/kiosk.sh" "$HOME/.config/labwc/autostart" \
      || echo "bash $HERE/tools/kiosk.sh &" >> "$HOME/.config/labwc/autostart"
  else
    mkdir -p "$HOME/.config/autostart"
    cat > "$HOME/.config/autostart/headunit-kiosk.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Head unit
Exec=bash $HERE/tools/kiosk.sh
X-GNOME-Autostart-enabled=true
EOF
  fi
fi

if [ "$TARGET" = pi ]; then
  step "HiFiBerry Digi2 Pro"
  CFG=/boot/firmware/config.txt
  if ! grep -q "^dtoverlay=hifiberry-digi-pro" "$CFG"; then
    echo "dtoverlay=hifiberry-digi-pro" | sudo tee -a "$CFG" >/dev/null
    echo "Added dtoverlay=hifiberry-digi-pro to $CFG - reboot to load it."
  fi
fi

step "Done"
echo "Backend:   http://localhost:8080   (systemctl --user status headunit)"
echo "Music:     $MUSIC  (tap Rescan in Library after adding files)"
[ "$KIOSK" = 1 ] && echo "Log out and back in (or reboot) to start the full-screen interface."
exit 0
