"""Engine data from the LS engine computer, through an OBDLink adapter.

The truck's PCM (GM P01, 12200411) speaks standard OBD-II over GM's Class 2
(J1850 VPW) bus. Class 2 is slow, so the most-watched numbers (rpm, throttle,
manifold pressure, timing) are read every pass and the slow-changing ones
(temperatures, fuel trims, load) every few passes.

Works with an OBDLink on USB (/dev/ttyUSB*) or Bluetooth (/dev/rfcomm*). With
no adapter found, it runs a clearly-labelled demo so the screen can be tested.
"""
import math
import random
import threading
import time

import ports

try:
    import obd
    obd.logger.setLevel(obd.logging.CRITICAL)
except Exception:  # library not installed yet
    obd = None

# key: (python-OBD command name, unit conversion, decimals)
FAST = ["rpm", "throttle", "map", "timing"]
SLOW = ["coolant", "iat", "load", "stft1", "ltft1", "stft2", "ltft2", "speed", "maf"]
PIDS = {
    "rpm": ("RPM", lambda q: q.magnitude, 0),
    "throttle": ("THROTTLE_POS", lambda q: q.magnitude, 0),
    "map": ("INTAKE_PRESSURE", lambda q: q.magnitude, 0),               # kPa
    "timing": ("TIMING_ADVANCE", lambda q: q.magnitude, 1),             # degrees
    "coolant": ("COOLANT_TEMP", lambda q: q.magnitude * 9 / 5 + 32, 0),  # °F
    "iat": ("INTAKE_TEMP", lambda q: q.magnitude * 9 / 5 + 32, 0),       # °F
    "load": ("ENGINE_LOAD", lambda q: q.magnitude, 0),                  # %
    "stft1": ("SHORT_FUEL_TRIM_1", lambda q: q.magnitude, 1),
    "ltft1": ("LONG_FUEL_TRIM_1", lambda q: q.magnitude, 1),
    "stft2": ("SHORT_FUEL_TRIM_2", lambda q: q.magnitude, 1),
    "ltft2": ("LONG_FUEL_TRIM_2", lambda q: q.magnitude, 1),
    "speed": ("SPEED", lambda q: q.magnitude * 0.621371, 0),            # mph
    "maf": ("MAF", lambda q: q.magnitude, 1),                           # g/s
}


def find_ports():
    """USB/Bluetooth serial ports, minus the one the relay board is using."""
    return ports.free_ports()


class Engine:
    def __init__(self, port=None):
        self.port = port
        self.conn = None
        self.values = {}
        self.updated = 0
        self.mode = "searching"        # searching / live / demo
        self.message = "Looking for the OBD adapter"
        self.unsupported = set()
        self._lock = threading.Lock()
        self._busy = threading.Lock()  # one conversation with the adapter at a time
        self._demo_t0 = time.time()
        self._last_try = time.time() - 5   # first look after ~5 s, once the relay board has claimed its port
        self.mil = None             # check engine light on/off (None: unknown)
        self.dtc_count = None       # stored trouble codes
        # Demo mode pretends there's one stored code, so Clear codes can be tried in the VM.
        self._demo_codes = [{"code": "P0442", "text": "Evaporative emission system small leak (demo code)"}]
        threading.Thread(target=self._run, daemon=True).start()

    # -- connection ---------------------------------------------------------------
    def _connect(self):
        if obd is None:
            return False
        candidates = [self.port] if self.port else find_ports()
        for p in candidates:
            try:
                c = obd.OBD(p, fast=False, timeout=1.0, check_voltage=False)
            except Exception:
                continue
            if c.status() == obd.OBDStatus.CAR_CONNECTED:
                self.conn = c
                self.unsupported = {k for k, (name, _, _) in PIDS.items()
                                    if not c.supports(getattr(obd.commands, name))}
                self.mode, self.message = "live", f"Connected to the engine computer ({c.protocol_name()})"
                return True
            # Adapter found, but the key is off or the engine computer isn't answering.
            if c.status() in (obd.OBDStatus.ELM_CONNECTED, obd.OBDStatus.OBD_CONNECTED):
                self.message = "Adapter found. Turn the key on to talk to the engine computer."
            else:
                self.message = "Found a device but it isn't answering like an OBD adapter"
            c.close()
        return False

    def _run(self):
        tick = 0
        while True:
            if self.conn is None:
                if time.time() - self._last_try > 10:
                    self._last_try = time.time()
                    with ports.probe_lock:
                        found = self._connect()
                    if found:
                        continue
                if find_ports():
                    # Adapter plugged in but the engine computer isn't answering (key off?).
                    self.mode = "waiting"
                    with self._lock:
                        self.values = {}
                else:
                    self.mode = "demo"
                    self.message = "Demo: plug in the OBDLink adapter to see live engine data"
                    self._demo()
                time.sleep(0.5)
                continue
            try:
                keys = FAST + (SLOW if tick % 4 == 0 else [])
                fresh = {}
                with self._busy:
                    for k in keys:
                        if k in self.unsupported:
                            continue
                        name, conv, dec = PIDS[k]
                        r = self.conn.query(getattr(obd.commands, name))
                        if not r.is_null():
                            fresh[k] = round(conv(r.value), dec)
                    if tick % 40 == 0:
                        st = self.conn.query(obd.commands.STATUS)
                        if not st.is_null():
                            self.mil, self.dtc_count = bool(st.value.MIL), int(st.value.DTC_count)
                    if tick % 4 == 0:
                        v = self.conn.query(obd.commands.ELM_VOLTAGE)
                        if not v.is_null():
                            fresh["volts"] = round(v.value.magnitude, 1)
                if not fresh and self.conn.status() != obd.OBDStatus.CAR_CONNECTED:
                    raise ConnectionError("engine computer stopped answering")
                with self._lock:
                    self.values.update(fresh)
                    self.updated = time.time()
                tick += 1
            except Exception:
                try:
                    self.conn.close()
                except Exception:
                    pass
                self.conn, self.mode = None, "searching"
                self.mil = self.dtc_count = None
                self.message = "Lost the engine computer. Reconnecting…"
                time.sleep(2)

    # -- demo ---------------------------------------------------------------------
    def _demo(self):
        t = time.time() - self._demo_t0
        rev = 1 if (t % 30) > 24 else 0          # a blip of throttle every 30 s
        rpm = 680 + 25 * math.sin(t * 1.3) + rev * 1800 * math.sin((t % 30 - 24) / 6 * math.pi)
        with self._lock:
            self.values = {
                "rpm": round(rpm), "throttle": round(rev * 35 * math.sin((t % 30 - 24) / 6 * math.pi)),
                "map": round(34 + rev * 40 + random.uniform(-1, 1)), "timing": round(18 + rev * 10 + random.uniform(-1, 1), 1),
                "coolant": round(min(196, 120 + t * 0.6)), "iat": 88, "load": round(18 + rev * 30),
                "stft1": round(random.uniform(-3, 3), 1), "ltft1": 2.3, "stft2": round(random.uniform(-3, 3), 1), "ltft2": 1.6,
                "speed": 0, "maf": round(5.8 + rev * 25, 1), "volts": 14.2,
            }
            self.updated = time.time()

    # -- API ------------------------------------------------------------------------
    def status(self):
        with self._lock:
            if self.mode == "demo":
                mil, count = bool(self._demo_codes), len(self._demo_codes)
            else:
                mil, count = self.mil, self.dtc_count
            return {"mode": self.mode, "message": self.message, "values": dict(self.values),
                    "mil": mil, "dtc_count": count,
                    "age": round(time.time() - self.updated, 1) if self.updated else None,
                    "unsupported": sorted(self.unsupported)}

    def codes(self):
        """Stored trouble codes, with GM/generic descriptions."""
        if self.mode != "live" or self.conn is None:
            if self.mode == "demo":
                return {"ok": True, "demo": True, "mil": bool(self._demo_codes), "codes": list(self._demo_codes)}
            return {"ok": False, "message": "Not connected to the engine computer"}
        with self._busy:
            st = self.conn.query(obd.commands.STATUS)
            r = self.conn.query(obd.commands.GET_DTC)
        codes = [{"code": c, "text": d} for c, d in (r.value or [])] if not r.is_null() else []
        mil = bool(st.value.MIL) if not st.is_null() else None
        return {"ok": True, "mil": mil, "codes": codes}

    def clear_codes(self):
        if self.mode == "demo":
            self._demo_codes = []
            return {"ok": True, "message": "Demo: codes cleared. (With the adapter connected, this clears the real engine computer.)"}
        if self.mode != "live" or self.conn is None:
            return {"ok": False, "message": "Not connected to the engine computer"}
        with self._busy:
            self.conn.query(obd.commands.CLEAR_DTC)
            st = self.conn.query(obd.commands.STATUS)
            if not st.is_null():
                self.mil, self.dtc_count = bool(st.value.MIL), int(st.value.DTC_count)
        return {"ok": True, "message": "Codes cleared. The check engine light turns off if the fault is gone."}
