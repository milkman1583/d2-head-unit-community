#!/usr/bin/env bash
# Repairs a VM installed before the boot-retry fix: makes the head unit service
# keep retrying until the shared folder is mounted, restarts it, and reopens
# the interface. No password needed.
#   bash /media/sf_pi-head-unit/tools/fix-service.sh
UNIT="$HOME/.config/systemd/user/headunit.service"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
if [ -f "$UNIT" ] && ! grep -q StartLimitIntervalSec "$UNIT"; then
  sed -i 's/^Wants=mpd.service$/Wants=mpd.service\nStartLimitIntervalSec=0/' "$UNIT"
fi
systemctl --user daemon-reload
systemctl --user reset-failed headunit.service 2>/dev/null
systemctl --user restart headunit.service
sleep 3
systemctl --user --no-pager status headunit.service | head -5
pkill -f "headunit/browser" 2>/dev/null; sleep 1
nohup bash "$HERE/tools/kiosk.sh" >/dev/null 2>&1 &
echo "Done."
