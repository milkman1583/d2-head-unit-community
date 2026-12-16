# Switches: lights and the exhaust valve

The **Switches** screen (Apps → Switches) turns extras on and off through an
**ESP32 8-channel relay board** plugged into the head unit by USB. Read SAFETY.md
first: nothing the truck needs to drive safely goes on this board.

## 1. Load the program onto the board (once)

1. Install the [Arduino IDE](https://www.arduino.cc/en/software) on any computer, then
   in **Boards Manager** add "esp32 by Espressif".
2. Open `firmware/relay-board/relay-board.ino`, choose **ESP32 Dev Module** and the
   board's port, and click **Upload**.
3. Check the relay pin list at the top of the file against your board's listing. If
   the relays click on when the board powers up, change `RELAY_ON_LEVEL` to `LOW`.

The board starts with every relay off and turns them all off again if the head unit
stops talking to it for 10 seconds.

## 2. Wire it

- **Board power:** its DC input from an ignition-switched, fused (2–3 A) 12 V feed.
  Check your board's input range first (many take 7–30 V).
- **USB:** board → head unit's USB hub. That's how the head unit talks to it.
- **Each light:** board relay → coil (terminals 85/86) of a 30–40 A automotive relay.
  The automotive relay's 30/87 contacts switch the light, from its own fused feed.
- **Exhaust cutout valve** (motor type with open and close wires): two automotive
  relays wired as a reversing pair, or follow the valve maker's diagram. Board relay 3
  drives it open, relay 4 closed, for a few seconds each; the software never turns
  both on together.

## 3. Tell the head unit what's connected

In `config.json` (see CONFIG.md):

```json
"switches": [
  {"id": "accent",   "name": "Accent lights",   "kind": "switch", "channel": 1},
  {"id": "interior", "name": "Interior lights", "kind": "switch", "channel": 2},
  {"id": "exhaust",  "name": "Exhaust valve",   "kind": "valve",
   "open_channel": 3, "close_channel": 4, "pulse_seconds": 4, "labels": ["Quiet", "Loud"]}
]
```

- `"kind": "switch"`: one relay, on or off.
- `"kind": "valve"`: one relay to open, one to close, run for `pulse_seconds`. Set that
  to how long your valve takes to travel fully (often 3–5 seconds). `labels` are the
  names for closed and open.

Without the board plugged in, the screen runs in **demo mode** so you can try it.
All switches turn off at key off; a valve stays where it is.
