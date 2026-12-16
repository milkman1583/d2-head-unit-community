# Safety

This is a hobby project shared by truck owners. It is not a certified automotive
product. You install and use it at your own risk, and you're responsible for
how it's wired and used in your vehicle.

## Driving

- **Video only in Park is on by default.** YouTube, Netflix, Plex and Teams only open
  while the truck is stopped, and close if it starts moving. The head unit learns the
  speed from the engine computer through an OBD-II adapter; with no adapter
  connected, video stays locked.
- You can turn the lock off in **Apps → Settings**. Only do that if the screen can't
  be seen from the driver's seat, or if you'll only watch while parked. Watching video
  while driving is dangerous and illegal in most places.
- Keep the screen's position and brightness from distracting you at night.
- Music, radio, Plexamp, cameras and the Engine screen are never locked. Don't fiddle
  with any of them while the truck is moving.

## Wiring and power

- **Fuse every power wire** as close to the battery or power source as you can:
  roughly 10 A for the 12 V-to-19 V converter feeding the mini PC, and 5 A for a
  12 V USB hub. Size wire for the fuse (16 AWG or heavier for 10 A).
- Use a **sealed automotive DC-DC converter** for the computer. Don't power a
  computer straight from the 12 V system; truck voltage swings from about 11 to
  15 V, with spikes.
- A **low-voltage disconnect** (set around 12.2 V) keeps a sleeping head unit
  from flattening your starting battery.
- Disconnect the battery before working on wiring. Protect wires from sharp
  edges, heat and moving parts.
- Relay boards: let the small relays switch the **coils of proper automotive
  relays**. Don't run headlights, fans or motors straight through them.

## Switches (lights, exhaust valve)

- **Never connect headlights, brake lights, turn signals or anything the truck needs
  to be driven safely to the relay board.** Keep those on their normal switches. The
  board is for extras: accent and interior lights, fog lights with their own switch
  as a backup, an exhaust cutout valve.
- If the head unit stops talking to the board for 10 seconds, every relay turns off.
  All lights on the board also turn off at key off.
- The board's relays only switch the coils of 30–40 A automotive relays. Fuse each
  load's power wire for that load (for example 10–15 A for a pair of LED light bars,
  as the light's maker recommends; an exhaust cutout motor usually 10 A).

## Software updates

- **Check for updates** in Settings only installs while the truck is stopped. If a new
  version doesn't start, the previous one is put back by itself.

## Engine computer

- The Engine screen only **reads** data, except **Clear codes**, which asks you
  to confirm first. Clearing codes turns off the check engine light but doesn't
  fix the fault behind it.
- Don't flash or tune your engine computer with this project. Use your proper
  tuning software for that.

## Network

- The head unit's own control page listens only on the head unit itself
  (`127.0.0.1`), not on your network.
- App sign-ins (YouTube, Plex, Home Assistant, etc.) are stored in the head
  unit's browser. Keep the mini PC physically secure, and sign out of
  accounts before selling or giving it away.
