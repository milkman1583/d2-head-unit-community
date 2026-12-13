#!/usr/bin/env bash
# One-step VM setup: installs the head unit, makes a small test music library,
# and opens the interface. Run from the VM's terminal:
#   bash /media/sf_pi-head-unit/vm-start.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"

# Before this works, your user needs the vboxsf (shared folder) and sudo groups:
#   su - -c "/usr/sbin/usermod -aG sudo,vboxsf $USER"   then restart the VM.

bash "$HERE/setup.sh" --target vm --music "$HOME/Music"
bash "$HERE/tools/make-test-music.sh"
sleep 2
curl -fs -X POST http://localhost:8080/api/library/update >/dev/null || true

echo
echo "All set. Starting the head unit interface..."
nohup bash "$HERE/tools/kiosk.sh" >/dev/null 2>&1 &
