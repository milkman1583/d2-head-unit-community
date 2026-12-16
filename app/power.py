"""Key off / key on.

When the truck is switched off, the head unit quiets every source, the screen
plays the grille-and-emblem goodbye, and then the computer goes to sleep.
When the key comes back on, the computer wakes and the screen plays the
startup animation again.

The ignition signal will come from the Pico board watching the ignition wire.
Until that's wired in, a test run (no sleep) can be started from the screen by
holding the clock for 3 seconds, or with:  curl -X POST localhost:8080/api/power/key-off?test=1
"""
import subprocess
import threading
import time

GOODBYE_SECONDS = 4.5      # how long the goodbye animation runs before sleep


class Power:
    def __init__(self, focus, sleep_command=("systemctl", "suspend")):
        self.focus = focus
        self.sleep_command = list(sleep_command)
        self.state = "on"          # on / goodbye
        self.since = time.time()
        self.test = False
        self._lock = threading.Lock()
        self.on_key_off = []       # other things to switch off at key off (e.g. lights)

    def status(self):
        return {"state": self.state, "since": self.since, "test": self.test,
                "goodbye_seconds": GOODBYE_SECONDS}

    def key_off(self, test=False):
        with self._lock:
            if self.state == "goodbye":
                return self.status()
            self.state, self.since, self.test = "goodbye", time.time(), test
        self.focus.quiet()
        for hook in self.on_key_off:
            try:
                hook()
            except Exception:
                pass
        threading.Thread(target=self._after_goodbye, daemon=True).start()
        return self.status()

    def key_on(self):
        with self._lock:
            self.state, self.since, self.test = "on", time.time(), False
        return self.status()

    def _after_goodbye(self):
        time.sleep(GOODBYE_SECONDS + 0.5)
        if self.state != "goodbye":
            return
        if self.test:
            time.sleep(2.5)          # stay dark briefly, then come back as if the key turned on
            self.key_on()
            return
        try:
            subprocess.run(self.sleep_command, timeout=20)
        except Exception:
            pass
        # Execution continues here once the computer wakes up.
        self.key_on()
