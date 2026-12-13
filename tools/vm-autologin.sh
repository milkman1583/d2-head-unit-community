#!/usr/bin/env bash
# Makes the VM behave like a head unit: logs in automatically, never locks or
# blanks the screen, and goes straight into the interface. Asks for your
# password once (to change the login settings), then restarts the VM.
#   bash /media/sf_pi-head-unit/tools/vm-autologin.sh
set -e

echo "== Screen: no lock, no blanking, no sleep"
gsettings set org.gnome.desktop.screensaver lock-enabled false
gsettings set org.gnome.desktop.session idle-delay 0
gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type 'nothing'
gsettings set org.gnome.desktop.notifications show-banners false

echo "== Automatic login for $USER"
CONF=/etc/gdm3/daemon.conf
sudo sed -i -E "s/^#?[[:space:]]*AutomaticLoginEnable[[:space:]]*=.*/AutomaticLoginEnable = true/; s/^#?[[:space:]]*AutomaticLogin[[:space:]]*=.*/AutomaticLogin = $USER/" "$CONF"
if ! grep -q '^AutomaticLoginEnable' "$CONF"; then
  sudo sed -i "/^\[daemon\]/a AutomaticLoginEnable = true\nAutomaticLogin = $USER" "$CONF"
fi
grep -E '^AutomaticLogin' "$CONF"

echo
echo "Done. Restarting in 5 seconds..."
sleep 5
sudo systemctl reboot
