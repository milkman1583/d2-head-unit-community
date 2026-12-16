"""Switches: lights and the exhaust valve, through the ESP32 relay board.

Each switch is set up in config.json ("switches"). Two kinds:

  {"id": "accent", "name": "Accent lights", "kind": "switch", "channel": 1}
      One relay: on or off.

  {"id": "exhaust", "name": "Exhaust valve", "kind": "valve",
   "open_channel": 3, "close_channel": 4, "pulse_seconds": 4,
   "labels": ["Quiet", "Loud"]}
      An electric exhaust cutout: one relay drives it open, another drives it
      closed, for a few seconds. Both are never on at once.

Safety: the board turns every relay off if the head unit stops talking to it,
all switches turn off at key off, and nothing here may control headlights,
brake lights or turn signals (keep those on their normal switches).
With no board connected, the screen runs in demo mode.
"""
import threading
import time

import ports

try:
    import serial          # pyserial
except Exception:
    serial = None

DEFAULT_SWITCHES = [
    {"id": "accent", "name": "Accent lights", "kind": "switch", "channel": 1},
    {"id": "interior", "name": "Interior lights", "kind": "switch", "channel": 2},
    {"id": "exhaust", "name": "Exhaust valve", "kind": "valve", "open_channel": 3, "close_channel": 4,
     "pulse_seconds": 4, "labels": ["Quiet", "Loud"]},
]


class Switches:
    def __init__(self, settings):
        self.settings = settings           # callable returning the current config
        self.conn = None
        self.port = None
        self.mode = "searching"            # searching / live / demo
        self.message = "Looking for the relay board"
        self.state = {}                    # id -> "on"/"off" or "open"/"closed"/"moving"
        self._lock = threading.Lock()      # one command on the wire at a time
        threading.Thread(target=self._run, daemon=True).start()

    def config(self):
        return self.settings().get("switches", DEFAULT_SWITCHES)

    # -- talking to the board ------------------------------------------------------
    def _send(self, cmd):
        with self._lock:
            self.conn.reset_input_buffer()
            self.conn.write((cmd + "\n").encode())
            reply = self.conn.readline().decode(errors="replace").strip()
        if not reply.startswith(("OK", "D2RELAY")):
            raise IOError(f"relay board said: {reply or 'nothing'}")
        return reply

    def _connect(self):
        if serial is None:
            return False
        wanted = self.settings().get("switches_port")
        with ports.probe_lock:
            for p in ([wanted] if wanted else ports.free_ports()):
                try:
                    c = serial.Serial(p, 115200, timeout=1.5)
                    time.sleep(1.6)                     # the ESP32 restarts when the port opens
                    c.reset_input_buffer()
                    c.write(b"HELLO\n")
                    reply = c.readline().decode(errors="replace").strip()
                except Exception:
                    continue
                if reply.startswith("D2RELAY"):
                    ports.CLAIMED.add(p)
                    self.conn, self.port = c, p
                    self.mode, self.message = "live", "Relay board connected"
                    return True
                c.close()
        return False

    def _run(self):
        last_try = 0
        while True:
            if self.conn is None:
                if time.time() - last_try > 15:
                    last_try = time.time()
                    if self._connect():
                        self._all_off_now()
                        continue
                if self.mode != "demo":
                    self.mode = "demo"
                    self.message = "Demo: plug in the relay board to switch real lights"
                time.sleep(1)
                continue
            try:
                self._send("PING")                      # keeps the board's safety timer happy
            except Exception:
                try:
                    self.conn.close()
                except Exception:
                    pass
                ports.CLAIMED.discard(self.port)
                self.conn, self.port = None, None
                self.mode, self.message = "searching", "Lost the relay board. Everything is off until it's back."
                self.state = {}
            time.sleep(3)

    def _relay(self, ch, on):
        if self.mode == "live":
            self._send(f"SET {int(ch)} {1 if on else 0}")

    def _all_off_now(self):
        if self.mode == "live":
            try:
                self._send("ALLOFF")
            except Exception:
                pass
        for s in self.config():
            if s.get("kind") == "switch":
                self.state[s["id"]] = "off"

    # -- what the screen uses ---------------------------------------------------------
    def status(self):
        out = []
        for s in self.config():
            st = self.state.get(s["id"])
            if st is None:
                st = "off" if s.get("kind") == "switch" else "unknown"
            out.append({"id": s["id"], "name": s.get("name", s["id"]), "kind": s.get("kind", "switch"),
                        "labels": s.get("labels"), "state": st})
        return {"mode": self.mode, "message": self.message, "switches": out}

    def set(self, sid, target):
        s = next((x for x in self.config() if x["id"] == sid), None)
        if s is None:
            raise KeyError(sid)
        if s.get("kind", "switch") == "switch":
            if target not in ("on", "off"):
                raise ValueError(target)
            self._relay(s["channel"], target == "on")
            self.state[sid] = target
            return self.status()
        # valve: drive it open or closed for a few seconds, never both at once
        if target not in ("open", "closed"):
            raise ValueError(target)
        if self.state.get(sid) == "moving":
            return self.status()
        self.state[sid] = "moving"
        threading.Thread(target=self._move_valve, args=(s, target), daemon=True).start()
        return self.status()

    def _move_valve(self, s, target):
        go = s["open_channel"] if target == "open" else s["close_channel"]
        stop = s["close_channel"] if target == "open" else s["open_channel"]
        try:
            self._relay(stop, False)
            time.sleep(0.3)                    # break before make
            self._relay(go, True)
            time.sleep(float(s.get("pulse_seconds", 4)))
        except Exception:
            pass
        finally:
            try:
                self._relay(go, False)
            except Exception:
                pass
        self.state[s["id"]] = target

    def all_off(self):
        """Key off: switch everything off (a valve stays where it is)."""
        self._all_off_now()
