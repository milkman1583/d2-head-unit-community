"""Software updates from GitHub, started from Settings.

The head unit folder is a git copy of the project. "Check for updates" asks
GitHub what's new; "Install update" runs tools/update.sh in the background,
which brings in the new version, restarts the head unit, and goes back to the
previous version by itself if the new one doesn't start within a minute.

Updates are refused while the truck is moving, or if files in the folder were
changed by hand (so nobody's own edits get overwritten).
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

STATE = Path.home() / ".local/share/headunit/update.json"


class Updates:
    def __init__(self, root, drive):
        self.root = Path(root)
        self.drive = drive
        self.checked = None

    def _git(self, *args, timeout=30):
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}   # never sit waiting for a password
        r = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True,
                           timeout=timeout, env=env)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "git failed")
        return r.stdout.strip()

    def is_git(self):
        return (self.root / ".git").exists()

    def _branch(self):
        return self._git("rev-parse", "--abbrev-ref", "HEAD") or "main"

    def last_result(self):
        try:
            return json.loads(STATE.read_text())
        except (OSError, ValueError):
            return {}

    def version(self):
        if not self.is_git():
            return {"git": False}
        try:
            line = self._git("log", "-1", "--format=%h|%cs|%s")
            h, date, subject = line.split("|", 2)
            return {"git": True, "commit": h, "date": date, "subject": subject,
                    "previous": self.last_result().get("previous")}
        except Exception as e:
            return {"git": True, "error": str(e)}

    def status(self):
        return {"version": self.version(), "last": self.last_result(), "checked": self.checked}

    def check(self):
        if not self.is_git():
            return {"ok": False, "message": "This copy wasn't installed from GitHub, so it can't update itself. See the README, \"Getting updates\"."}
        branch = self._branch()
        try:
            self._git("fetch", "--quiet", "origin", branch, timeout=60)
        except subprocess.TimeoutExpired:
            return {"ok": False, "message": "GitHub didn't answer. Check the internet connection."}
        except RuntimeError as e:
            msg = str(e)
            if "Permission denied" in msg or "Authentication" in msg or "could not read" in msg:
                return {"ok": False, "message": "GitHub refused the connection. Run tools/setup-updates.sh once to give the head unit its access key."}
            return {"ok": False, "message": "Couldn't reach GitHub: " + msg}
        new = self._git("log", "--format=%h|%cs|%s", f"HEAD..origin/{branch}")
        changes = [dict(zip(("commit", "date", "subject"), l.split("|", 2))) for l in new.splitlines() if l]
        self.checked = {"time": time.time(), "count": len(changes)}
        return {"ok": True, "count": len(changes), "changes": changes[:10],
                "message": "Up to date." if not changes else f"{len(changes)} update{'s' if len(changes) != 1 else ''} available."}

    def _refuse(self):
        d = self.drive.status([])
        if d.get("speed") is not None and d["speed"] >= 3:
            return "Updates install only while the truck is stopped."
        if self._git("-c", "core.fileMode=false", "status", "--porcelain", "--untracked-files=no"):
            return "Some project files were changed by hand, so updating could overwrite them. Ask Claude to save or undo those changes first."
        return None

    def install(self, to=None):
        """Start an update (or, with to=<commit>, go back to that version)."""
        if not self.is_git():
            return {"ok": False, "message": "This copy can't update itself (not installed from GitHub)."}
        why = self._refuse()
        if why:
            return {"ok": False, "message": why}
        branch = self._branch()
        target = to or f"origin/{branch}"
        # Run a copy of the script (the update replaces the original), outside the
        # head unit's own service (the update restarts that service).
        tmp = Path(tempfile.mkdtemp(prefix="headunit-update-")) / "update.sh"
        shutil.copy(self.root / "tools/update.sh", tmp)
        cmd = ["bash", str(tmp), target, str(self.root)]
        if shutil.which("systemd-run"):
            cmd = ["systemd-run", "--user", "--collect", "--quiet", "--unit", f"headunit-update-{int(time.time())}"] + cmd
        else:
            cmd = ["setsid"] + cmd
        subprocess.Popen(cmd, cwd=str(self.root), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({**self.last_result(), "result": "installing",
                                     "message": "Installing…", "time": time.time()}))
        return {"ok": True, "message": "Installing. The screen will restart in about a minute."}
