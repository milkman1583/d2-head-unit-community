"""USB serial ports shared by the OBD adapter and the relay board.

Both show up as /dev/ttyUSB* or /dev/ttyACM*. The relay board is found first
(it answers HELLO); the engine reader then skips any port the board claimed,
so the two never talk over each other.
"""
import glob
import threading

CLAIMED = set()            # ports in use by the relay board
probe_lock = threading.Lock()   # one program probes ports at a time


def serial_ports():
    return sorted(set(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*") + glob.glob("/dev/rfcomm*")))


def free_ports():
    return [p for p in serial_ports() if p not in CLAIMED]
