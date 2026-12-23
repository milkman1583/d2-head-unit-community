#!/usr/bin/env bash
# Makes a test computer (e.g. the VirtualBox VM at home) a GitHub copy of the head
# unit, just like the truck, so Settings -> Check for updates works there too.
#
#   bash setup-test-vm.sh git@github.com:YOU/YOUR-REPO.git [branch]
#
# The test copy follows the "testing" branch by default: try changes at home
# first, then move them to "main", which is what the truck follows.
# Run it again after adding the key it prints to GitHub (Settings -> Deploy keys,
# read-only). Your settings, emblem and music from the old copy are kept.
set -euo pipefail
REPO="${1:?Usage: bash setup-test-vm.sh git@github.com:YOU/YOUR-REPO.git [branch]}"
BRANCH="${2:-testing}"
DEST="$HOME/head-unit"
KEY="$HOME/.ssh/headunit_deploy"
OLD="$(cd "$(dirname "$0")/.." && pwd)"     # the copy this script was run from
SSH="ssh -i $KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"

command -v git >/dev/null || sudo apt-get install -y git

if [ ! -f "$KEY" ]; then
  mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"
  ssh-keygen -q -t ed25519 -N "" -f "$KEY" -C "test VM"
fi
HOST="${REPO#*@}"; HOST="${HOST%%:*}"
# (GitHub always ends this test with "no shell access", so read the words, not the exit code.)
HELLO="$($SSH -T "git@$HOST" 2>&1 || true)"
if ! grep -qi "successfully authenticated" <<<"$HELLO"; then
  echo
  echo "GitHub doesn't know this computer yet. Add this read-only key to the repository"
  echo "(Settings -> Deploy keys -> Add deploy key, title \"Test VM\", write access off):"
  echo
  cat "$KEY.pub"
  echo
  [ -n "$HELLO" ] && echo "(GitHub said: $HELLO)" && echo
  echo "Then run this script again."
  exit 2
fi

if [ ! -d "$DEST/.git" ]; then
  GIT_SSH_COMMAND="$SSH" git clone "$REPO" "$DEST"
fi
cd "$DEST"
git config core.sshCommand "$SSH"
git config core.fileMode false
git fetch --quiet origin
if git rev-parse --verify --quiet "origin/$BRANCH" >/dev/null; then
  git checkout -q -B "$BRANCH" "origin/$BRANCH"
else
  echo "There's no \"$BRANCH\" branch on GitHub yet; following main for now."
  BRANCH=main; git checkout -q main
fi

# Keep the old copy's settings and emblem.
if [ "$OLD" != "$DEST" ]; then
  [ -f "$DEST/config.json" ] || { [ -f "$OLD/config.json" ] && cp "$OLD/config.json" "$DEST/config.json"; } || true
  for f in "$OLD"/emblem.png "$OLD"/emblem-custom.*; do
    [ -f "$f" ] && [ ! -f "$DEST/$(basename "$f")" ] && cp "$f" "$DEST/"
  done
fi

MUSIC="$(sed -n 's/^music_directory *"\(.*\)"/\1/p' "$HOME/.config/mpd/mpd.conf" 2>/dev/null | head -1)"
bash "$DEST/setup.sh" --target vm --music "${MUSIC:-$HOME/Music}"

# Restart the screen from the new copy.
pkill -f "headunit/browser" 2>/dev/null || true
sleep 2
nohup bash "$DEST/tools/kiosk.sh" >/dev/null 2>&1 &
echo
echo "Done. This computer now runs the head unit from GitHub ($BRANCH branch)."
