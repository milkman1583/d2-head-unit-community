# Hardware

Everything except the touchscreen, which is your choice of size and mounting.
Prices change; these are the kinds of parts that work. Read SAFETY.md first.

## The computer

| Part | Notes |
|---|---|
| Mini PC, e.g. **ASUS NUC 14 Essential (Intel N150)** barebone | Low power, runs on 19 V DC. Add memory and a drive. |
| 16 GB DDR5-4800 SO-DIMM | One slot. |
| 2 TB M.2 2280 NVMe SSD | System plus music library. |
| Raspberry Pi 5 + HiFiBerry Digi2 Pro | Alternative to the mini PC (`setup.sh --target pi`). |

## Power (12 V truck → computer)

| Part | Notes |
|---|---|
| Sealed **12 V → 19 V DC-DC converter, 5–10 A** | Input range down to **10 V or lower**; low no-load current. Wire leads are short; extend with 14–16 AWG. |
| 5.5 × 2.5 mm DC plug lead | Check against the mini PC's own adapter. |
| Inline fuse holder + **10 A** fuse | Close to the power tap. |
| **Low-voltage disconnect**, adjustable | Set around 12.2 V, so a sleeping head unit can't flatten the battery. |

Wiring: battery (constant 12 V) → 10 A fuse → low-voltage disconnect → converter →
mini PC. The computer sleeps at key off and wakes at key on.

**Ignition signal:** a Raspberry Pi Pico (USB) reading the ignition wire through a
voltage divider or optocoupler lets the head unit know about key on/off and wake from
sleep. (Planned: `power.py` already has the key-off/key-on hooks.)

## Audio

| Part | Notes |
|---|---|
| USB-to-optical (S/PDIF) adapter, or a USB DAC with optical out (e.g. Topping D10s) | Must play at the file's own sample rate (avoid ones fixed at 48 kHz), 24-bit, USB Audio Class 2 (no drivers). |
| TOSLINK cable | To your DSP amplifier's optical input. |

## Extras

| Part | For |
|---|---|
| Powered **12 V industrial USB hub** (7-port, wide DC input) | The mini PC has few USB ports. Wire it to an ignition-switched, **5 A** fused feed. |
| **RTL-SDR Blog V4** + Motorola-to-SMA adapter | FM radio through the truck's antenna. |
| **Carlinkit CPC200-CCPA** | Wireless CarPlay and Android Auto (with the LIVI app). |
| OBD-II adapter (OBDLink EX USB, or SX/MX+) | Engine screen and the video safety lock's speed signal. |
| USB video capture adapter | Analog cameras. |
| 5G/LTE router (e.g. GL.iNet Spitz AX) | Internet in the truck. |
| ESP32 8-channel relay board (7–30 V DC input) + automotive relays | Lights and exhaust valve switching. |
