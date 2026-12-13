#!/usr/bin/env bash
# Applies the latest head unit changes in the VM:
#  - connects Documents\pi-head-unit\music (on the PC) to the Library as "PC music"
#  - restarts the head unit service and screen
#  - saves what Plexamp reports to probe.txt (for checking the Now Playing link)
HU="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$HOME/Music"
if [ -d "$HU/music" ] && [ ! -e "$HOME/Music/PC music" ]; then
  ln -s "$HU/music" "$HOME/Music/PC music"
fi
"$HOME/.local/share/headunit/venv/bin/pip" install -q -r "$HU/requirements.txt"
systemctl --user restart headunit.service
for _ in $(seq 1 20); do curl -fs http://localhost:8080/api/status >/dev/null && break; sleep 1; done
curl -fs -X POST http://localhost:8080/api/library/update >/dev/null
bash "$HU/tools/probe-plexamp.sh" >/dev/null 2>&1
pkill -f "headunit/browser" 2>/dev/null; sleep 2
nohup bash "$HU/tools/kiosk.sh" >/dev/null 2>&1 &
echo "Updated."
