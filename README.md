# D2 Head Unit

A custom touchscreen head unit for classic trucks, built by an owner of a
**1937 International D2 pickup** and shared with other owners. It runs on a
small Linux mini PC (or a Raspberry Pi 5) behind the dash and is styled to
look like it belongs in the truck: gloss black, chrome trim and Art Deco
details, with blue accents.

You can try the whole thing on your home computer in a virtual machine before
buying any hardware.

> **Read [SAFETY.md](SAFETY.md) before installing anything in a vehicle.**
> Video apps only play when the truck is stopped (you can change that in
> Settings, at your own risk).

## What it does

- **Startup and shutdown:** chrome grille bars light up and your truck's emblem
  fades in. When you switch off, it plays in reverse and the screen goes dark.
- **Now Playing:** album art, big touch controls, drag to seek, and a readout of
  the file's sample rate and bit depth, with a **Bit-perfect** badge when the
  sound reaches your amplifier untouched.
- **Music library:** your own FLAC/MP3 collection, Artists → Albums → Tracks.
- **Plexamp:** Plex's music player, built in. Now Playing follows it.
- **FM radio** through a USB radio stick, with six presets.
- **Apps:** CarPlay / Android Auto (with a Carlinkit adapter), YouTube, Netflix,
  Plex, Teams and Home Assistant, each full screen with a chrome Home button.
- **One source at a time,** like a factory stereo: starting one pauses the others.
- **Engine screen:** tachometer, water temperature, battery voltage, throttle,
  timing, fuel trims, a check engine lamp, and reading and clearing trouble codes
  (OBD-II).
- **Switches:** lights and an electric exhaust valve (quiet/loud) through an ESP32
  relay board. See [docs/SWITCHES.md](docs/SWITCHES.md).
- **Updates from GitHub** with one button in Settings, with automatic roll-back if an
  update doesn't start.
- **Cameras:** front and rear views.
- **Climate screen** (preview: wiring to your A/C controls is up to you).
- **Settings:** truck name, your emblem picture, the video safety lock and your
  Home Assistant address, all with a built-in touch keyboard.

## Try it on your computer first (VirtualBox)

1. Install [VirtualBox](https://www.virtualbox.org/) and download the
   **Debian 13 "trixie" amd64 netinst** ISO from debian.org.
2. Create a VM: Debian 64-bit, 4 GB memory, 2–4 CPUs, 25 GB disk. The unattended
   install with the GNOME desktop is fine.
3. Download this project (green **Code** button → Download ZIP), unzip it, and in the
   VM's **Settings → Shared Folders** add that folder with the name `pi-head-unit`,
   **Auto-mount** on. Install Guest Additions (Devices → Insert Guest Additions CD).
4. In the VM's terminal:
   ```bash
   bash /media/sf_pi-head-unit/vm-start.sh
   ```
   It installs everything, makes a small test music library, and opens the head
   unit full screen. **Alt+F4** closes it to get back to the desktop.

Tip: if your keyboard doesn't reach the VM, use **Input → Keyboard → Soft Keyboard**
in the VirtualBox window, and turn on **Devices → Shared Clipboard → Bidirectional**
so you can paste commands.

## Install in the truck (mini PC)

1. Put **Debian 13** (desktop) on the mini PC, with automatic login.
2. Download the project **with git**, so it can update itself later. Plug in your
   USB-to-optical (or USB DAC) adapter, then:
   ```bash
   sudo apt install -y git
   git clone https://github.com/milkman1583/d2-head-unit-community.git ~/head-unit
   cd ~/head-unit && bash setup.sh --target pc --music ~/Music
   ```
   Add `--audio-card NAME` if you have more than one USB audio device (`aplay -l`
   lists them).
3. Reboot. Then open **Apps → Settings** to set your truck's name, emblem picture and
   Home Assistant address.
4. Optional extras: `bash tools/install-plexamp.sh` (needs a Plex Pass).

A **Raspberry Pi 5** with a HiFiBerry Digi2 Pro also works: `bash setup.sh --target pi`.

## Getting updates

Open **Apps → Settings → Check for updates**. It lists what's new and installs it with
one tap (only while the truck is stopped). If the new version doesn't start, the head
unit goes back to the previous one by itself, and **Go back to the previous version**
is there if you don't like a change.

If you keep your own copy of the project in a **private** GitHub repository, run
`bash tools/setup-updates.sh` once: it makes a read-only key and tells you where to
add it on GitHub.

See [docs/HARDWARE.md](docs/HARDWARE.md) for parts and power wiring, and
[docs/CONFIG.md](docs/CONFIG.md) for every setting.

## Make it your own with Claude

This project was built by talking with Claude, and you can keep going the same way.

- **Claude Code** (recommended): open this folder with Claude Code. It reads
  [CLAUDE.md](CLAUDE.md) automatically, so it already knows how the project is laid
  out, its style rules, and how to test changes.
- **The Claude app:** start a conversation with the prompt in
  [docs/STARTER-PROMPT.md](docs/STARTER-PROMPT.md), then attach or paste the files you
  want to change.

Ideas people have asked for: gauges for oil pressure, lights and exhaust-valve
switches, a voice assistant, A/C control for their particular kit.

## Folder layout

```
app/                 the head unit (Python back end + touch interface)
  server.py          web server and all the API endpoints
  static/            the screens: index.html, app.css, app.js
  music.py radio.py plexamp.py engine.py cameras.py carplay.py
  focus.py           one-source-at-a-time rules
  drive.py           video-only-in-Park safety lock
  power.py           key off / key on (goodbye animation, sleep)
  switches.py        lights and exhaust valve (relay board)
  updates.py         Check for updates / install / go back
firmware/            program for the ESP32 relay board
tools/               installers, kiosk launcher, kiosk browser extension
docs/                hardware, settings, starter prompt for Claude
setup.sh             installer (pc, vm or pi)
config.example.json  default settings (your own go in config.json)
```

## License

MIT: use it, change it and share it. See [LICENSE](LICENSE). The Josefin Sans font is
under the SIL Open Font License (`app/static/fonts/OFL-LICENSE.txt`). Trademarks and
emblems belong to their owners; this project doesn't include any. Add a picture of
your own truck's emblem in Settings.
