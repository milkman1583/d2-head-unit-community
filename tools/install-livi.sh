#!/usr/bin/env bash
# Installs LIVI, the app that runs CarPlay / Android Auto through the Carlinkit dongle.
#
#   bash tools/install-livi.sh
#
# Runs LIVI's own installer (github.com/f-io/LIVI), which downloads LIVI to
# ~/LIVI/LIVI.AppImage and sets up the parts it needs: its packages, the dongle and
# phone permissions (udev rules) and the touch and Bluetooth helpers. It asks a few
# questions; the defaults are fine. Then this script removes LIVI's own "start at
# login", because the head unit starts LIVI when you tap CarPlay.
# Run it again any time to update LIVI.
set -euo pipefail
[ "$(id -u)" = 0 ] && { echo "Run this as your normal user (not with sudo); it asks for your password when needed."; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
curl -fL --retry 3 -o "$TMP/install.sh" https://raw.githubusercontent.com/f-io/LIVI/main/scripts/install/install.sh
bash "$TMP/install.sh" --desktop
# LIVI's display program needs libseat (its developers' advice; without it LIVI quits
# with "the compositor closed ... 32512").
sudo apt-get install -y libseat1

# The head unit opens LIVI itself; don't let it take over the screen at every login.
rm -f "$HOME/.config/autostart/LIVI.desktop"
# An older copy from the head unit's first installer, if there is one.
[ -f "$HOME/LIVI/LIVI.AppImage" ] && rm -f "$HOME/LIVI.AppImage"

echo
echo "Done. Restart the computer, then tap CarPlay on the head unit."
