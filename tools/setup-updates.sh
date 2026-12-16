#!/usr/bin/env bash
# One-time setup so the Settings screen's "Check for updates" can reach GitHub.
#
# Public copy (anyone's): nothing to do, it just works.
# Private copy (your own repository): this makes a read-only access key for the
# head unit and tells you where to paste it on GitHub. The key can only READ
# that one repository; it can't change anything.
#
#   bash tools/setup-updates.sh
set -e
HU="$(cd "$(dirname "$0")/.." && pwd)"
cd "$HU"
if [ ! -d .git ]; then
  echo "This folder wasn't downloaded with git, so it can't update itself."
  echo "Install it with:  git clone https://github.com/OWNER/REPOSITORY.git"
  exit 1
fi
URL="$(git remote get-url origin)"
echo "Updates come from: $URL"
if GIT_TERMINAL_PROMPT=0 git ls-remote --heads origin >/dev/null 2>&1; then
  echo "GitHub can already be reached. Nothing to set up."
  exit 0
fi

# Private repository: switch to SSH with a read-only deploy key.
REPO="$(echo "$URL" | sed -E 's#(https://github.com/|git@github.com:)##; s#\.git$##')"
KEY="$HOME/.ssh/headunit_deploy"
mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"
[ -f "$KEY" ] || ssh-keygen -t ed25519 -N "" -C "head unit (read-only)" -f "$KEY" >/dev/null
git remote set-url origin "git@github.com:$REPO.git"
git config core.sshCommand "ssh -i $KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"

cat <<MSG

== One step on GitHub ==
1. Open  https://github.com/$REPO/settings/keys/new
2. Title: Head unit
3. Key: copy everything on the next line
$(cat "$KEY.pub")
4. Leave "Allow write access" UNCHECKED, then click "Add key".

Then run this script again to check it works.
MSG
