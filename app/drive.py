"""Video only in Park.

Watching video while driving is dangerous, so by default the head unit only
opens video apps (YouTube, Netflix, Plex, Teams) when it knows the truck is
stopped, and closes them if the truck starts moving. Music, radio, Plexamp,
Home Assistant, the Engine screen and the cameras are never blocked.

How it knows the truck is stopped: vehicle speed from the engine computer
(OBD-II adapter). If there's no speed signal, video stays locked, because
"unknown" isn't the same as "parked".

An owner can switch the lock off in Settings. That's their decision for their
own vehicle; it's on by default for everyone.
"""
import time

MOVING_MPH = 3        # at or above this speed the truck counts as moving


class Drive:
    def __init__(self, engine, settings):
        self.engine = engine
        self.settings = settings          # callable returning the current config dict

    def video_lock_on(self):
        return bool(self.settings().get("video_lock", True))

    def speed(self):
        """Current speed in mph, or None if the head unit can't tell."""
        st = self.engine.status()
        if st.get("mode") != "live":
            return None
        age = st.get("age")
        v = st.get("values", {}).get("speed")
        if v is None or age is None or age > 5:
            return None
        return float(v)

    def status(self, video_hosts):
        lock_on = self.video_lock_on()
        mph = self.speed()
        if not lock_on:
            locked, reason = False, None
        elif mph is None:
            locked, reason = True, "no_signal"
        elif mph >= MOVING_MPH:
            locked, reason = True, "moving"
        else:
            locked, reason = False, None
        messages = {
            "moving": "Video is paused while the truck is moving.",
            "no_signal": "Video only plays in Park. The head unit needs the engine adapter to know the truck is stopped.",
        }
        return {"video_lock": lock_on, "locked": locked, "reason": reason,
                "message": messages.get(reason, ""), "speed": mph,
                "video_hosts": video_hosts, "time": time.time()}
