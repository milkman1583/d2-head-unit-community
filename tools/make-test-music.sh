#!/usr/bin/env bash
# Makes a small tagged FLAC library for testing, with cover art:
#   "Format Check": a 1 kHz tone at 44.1/16, 48/24, 96/24 and 192/24, so you
#                   can confirm the output readout and bit-perfect badge.
#   "Test Signals": pink noise, a 20 Hz to 20 kHz sweep, and a -20 dBFS tone.
#                   Turn the volume DOWN before playing these in the truck.
# Usage: tools/make-test-music.sh [output folder]   (default ~/Music/Head Unit Test)
set -euo pipefail
OUT="${1:-$HOME/Music/Head Unit Test}"
ART="HU Test"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$OUT/Format Check" "$OUT/Test Signals"

cover() {  # cover <file> <color1> <color2>
  ffmpeg -loglevel error -y -f lavfi -i "gradients=s=600x600:c0=$2:c1=$3:x0=0:y0=0:x1=600:y1=600:d=1" \
    -frames:v 1 "$1" 2>/dev/null \
  || ffmpeg -loglevel error -y -f lavfi -i "color=c=$2:s=600x600:d=1" -frames:v 1 "$1"
}

flac() {  # flac <lavfi audio> <rate> <sample_fmt> <seconds> <cover> <album> <track> <title> <out>
  local bits=(); [ "$3" = s32 ] && bits=(-bits_per_raw_sample 24)
  ffmpeg -loglevel error -y -f lavfi -i "$1" -i "$5" -map 0:a -map 1:v \
    -t "$4" -ac 2 -ar "$2" -sample_fmt "$3" -c:a flac "${bits[@]}" -c:v mjpeg -disposition:v attached_pic \
    -metadata:s:v comment="Cover (front)" \
    -metadata artist="$ART" -metadata album_artist="$ART" -metadata album="$6" \
    -metadata track="$7" -metadata title="$8" -metadata date="2026" "$9"
}

cover "$TMP/fc.jpg" 0xe8a33d 0x3a2410
cover "$TMP/ts.jpg" 0x3d7fe8 0x101a3a

TONE="sine=frequency=1000:sample_rate=192000,volume=-12dB"
flac "$TONE" 44100  s16 20 "$TMP/fc.jpg" "Format Check" 1 "1 kHz - 44.1 kHz 16-bit" "$OUT/Format Check/01 44.1k 16bit.flac"
flac "$TONE" 48000  s32 20 "$TMP/fc.jpg" "Format Check" 2 "1 kHz - 48 kHz 24-bit"   "$OUT/Format Check/02 48k 24bit.flac"
flac "$TONE" 96000  s32 20 "$TMP/fc.jpg" "Format Check" 3 "1 kHz - 96 kHz 24-bit"   "$OUT/Format Check/03 96k 24bit.flac"
flac "$TONE" 192000 s32 20 "$TMP/fc.jpg" "Format Check" 4 "1 kHz - 192 kHz 24-bit"  "$OUT/Format Check/04 192k 24bit.flac"

flac "anoisesrc=color=pink:amplitude=0.25:sample_rate=48000" 48000 s32 60 "$TMP/ts.jpg" \
  "Test Signals" 1 "Pink noise (turn volume down)" "$OUT/Test Signals/01 Pink noise.flac"
# Logarithmic sweep 20 Hz -> 20 kHz over 30 s
T=30
flac "aevalsrc='0.3*sin(2*PI*20*$T/log(1000)*(pow(1000,t/$T)-1))':s=48000:d=$T" 48000 s32 $T "$TMP/ts.jpg" \
  "Test Signals" 2 "Sweep 20 Hz - 20 kHz" "$OUT/Test Signals/02 Sweep.flac"
flac "sine=frequency=1000:sample_rate=48000,volume=-20dB" 48000 s32 30 "$TMP/ts.jpg" \
  "Test Signals" 3 "1 kHz at -20 dBFS" "$OUT/Test Signals/03 1k -20dBFS.flac"

echo "Test library written to: $OUT"
