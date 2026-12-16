# Settings (`config.json`)

The Settings screen (**Apps → Settings**) changes the common things: truck name,
emblem picture, the video safety lock and your Home Assistant address. Everything
else lives in `config.json` in the project folder. It's created from
`config.example.json` the first time and is never uploaded to GitHub. After editing
it by hand, restart the back end: `systemctl --user restart headunit`.

| Setting | What it does |
|---|---|
| `"name"` | Truck name, shown at startup if there's no emblem picture. |
| `"video_lock"` | `true` (default): video apps only in Park. `false`: no lock (your responsibility; see SAFETY.md). |
| `"boot"` | Startup screen: `"emblem"` (picture file in the project folder), `"remove_white_edges"` (make a white background transparent), `"min_seconds"`. |
| `"apps"` | The app tiles: `id`, `name`, `url`, plus `"video": true` for video apps (covered by the lock) and `"pauses_music": false` for apps you use while listening. |
| `"cameras"` | Camera views; see below. |
| `"radio"` | `"output"`: ALSA device for FM audio (`default` or e.g. `hw:CARD=D10s`); `"gain"`. |
| `"carplay"` | `"app"`: path to the LIVI AppImage. |
| `"engine"` | `"port"`: the OBD adapter's serial port, if it isn't found by itself (e.g. `/dev/rfcomm0` for Bluetooth). |
| `"plexamp"` | `"url"`: Plexamp headless (default `http://localhost:32500`). |
| `"music_dir"` | Where your music is (default `~/Music`). |
| `"switches"` | Lights and the exhaust valve on the relay board; see [SWITCHES.md](SWITCHES.md). |
| `"switches_port"` | The relay board's serial port, if it isn't found by itself. |
| `"power"` | `"sleep_command"`: what runs at key off (default `["systemctl", "suspend"]`). |

## Cameras

| `"source"` | What it is |
|---|---|
| `"test:pattern"`, `"test:bars"` | Built-in test pictures |
| `"/dev/video0"` | USB camera, or a USB capture adapter for an analog camera |
| `"rtsp://user:pass@CAMERA-IP/stream1"` | IP camera |
| `"file:/home/you/clip.mp4"` | A video clip on loop |

`"mirror": true` flips the picture left to right, as rear cameras usually are.

## Bluetooth OBD adapter

USB adapters are found by themselves. For a Bluetooth adapter (e.g. OBDLink MX+), pair
it once, bind it to a serial port (`sudo rfcomm bind 0 <adapter address>`), and set
`"engine": {"port": "/dev/rfcomm0"}`.
