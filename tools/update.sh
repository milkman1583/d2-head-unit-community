#!/usr/bin/env bash
# Installs a version of the head unit and makes sure it starts.
#   bash tools/update.sh origin/main      (latest from GitHub; run by the Settings button)
#   bash tools/update.sh <commit>         (a specific version, e.g. to go back)
# If the head unit doesn't answer within 60 seconds after the change, this puts
# the previous version back and restarts it, so a bad update can't leave the
# truck without a working screen.
set -u
TARGET="${1:-origin/main}"
HU="${2:-$(cd "$(dirname "$0")/.." && pwd)}"   # the Settings button passes the folder
STATE="$HOME/.local/share/headunit/update.json"
VENV="$HOME/.local/share/headunit/venv"
mkdir -p "$(dirname "$STATE")"
cd "$HU"

write_state() {  # result, message, previous
  printf '{"result": "%s", "message": "%s", "previous": "%s", "time": %s}\n' "$1" "$2" "$3" "$(date +%s)" > "$STATE"
}

healthy() {
  for _ in $(seq 1 60); do
    curl -fs http://localhost:8080/api/status >/dev/null && return 0
    sleep 1
  done
  return 1
}

restart_all() {
  "$VENV/bin/pip" install -q -r requirements.txt >/dev/null 2>&1
  systemctl --user restart headunit.service
}

reopen_screen() {
  pkill -f "headunit/browser" 2>/dev/null; sleep 2
  nohup bash "$HU/tools/kiosk.sh" >/dev/null 2>&1 &
}

PREV="$(git rev-parse HEAD)"
if ! git reset --hard --quiet "$TARGET"; then
  write_state failed "Couldn't switch to the new version." "$PREV"
  exit 1
fi
NEW="$(git rev-parse --short HEAD)"
restart_all
if healthy; then
  write_state ok "Now running version $NEW." "$(git rev-parse --short "$PREV")"
  reopen_screen
  exit 0
fi

# The new version didn't come up: put the old one back.
git reset --hard --quiet "$PREV"
restart_all
healthy
write_state rolled_back "The new version didn't start, so the previous one was put back." ""
reopen_screen
exit 1
