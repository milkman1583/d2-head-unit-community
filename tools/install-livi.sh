#!/usr/bin/env bash
# Installs LIVI, the app that runs CarPlay / Android Auto through the Carlinkit dongle.
#
#   bash tools/install-livi.sh
#
# Downloads the newest LIVI release for this computer from GitHub (f-io/LIVI),
# saves it as ~/LIVI.AppImage (where the head unit looks for it), and lets your user
# talk to the dongle. Run it again any time to update LIVI.
set -euo pipefail
DEST="$HOME/LIVI.AppImage"
step() { printf '\n\033[1;33m== %s\033[0m\n' "$*"; }

case "$(uname -m)" in
  x86_64) ARCH_RE='(x64|x86_64|amd64)' ;;
  aarch64|arm64) ARCH_RE='(arm64|aarch64)' ;;
  *) echo "LIVI has no build for $(uname -m)."; exit 1 ;;
esac

step "Packages AppImages need"
sudo apt-get install -y curl libfuse2t64 2>/dev/null || sudo apt-get install -y curl libfuse2

step "Finding the newest LIVI"
URL="$(curl -fsSL https://api.github.com/repos/f-io/LIVI/releases/latest \
  | grep -o '"browser_download_url": *"[^"]*"' | cut -d'"' -f4 \
  | grep -iE "linux.*${ARCH_RE}.*\.AppImage$|${ARCH_RE}.*linux.*\.AppImage$|${ARCH_RE}\.AppImage$" | head -1 || true)"
if [ -z "$URL" ]; then
  echo "Couldn't find a LIVI download for this computer. Download the Linux AppImage by hand from"
  echo "https://github.com/f-io/LIVI/releases and save it as $DEST, then run: chmod +x $DEST"
  exit 1
fi
echo "$URL"

step "Downloading"
curl -fL --retry 3 -o "$DEST.part" "$URL"
mv "$DEST.part" "$DEST"
chmod +x "$DEST"

step "Letting your user talk to the Carlinkit dongle"
sudo tee /etc/udev/rules.d/52-carlinkit.rules >/dev/null <<'EOF'
# Carlinkit CarPlay / Android Auto dongles (CPC200 series)
SUBSYSTEM=="usb", ATTR{idVendor}=="1314", ATTR{idProduct}=="152[01]", MODE="0660", TAG+="uaccess"
EOF
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=usb --attr-match=idVendor=1314 || true

echo
echo "Done. Unplug the dongle and plug it back in, then tap CarPlay on the head unit."
echo "The first time, set LIVI up in its own settings (screen size, phone pairing)."
