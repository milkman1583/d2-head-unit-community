#!/usr/bin/env bash
# Records what Plexamp's local player interface reports, for setting up the head unit.
OUT="$(cd "$(dirname "$0")/.." && pwd)/probe.txt"
{
  for p in "/resources" "/player/timeline/poll?wait=0&commandID=1" "/player/timeline/poll?wait=0&commandID=2&type=music"; do
    echo "===== GET $p"
    curl -s -m 5 -H "X-Plex-Client-Identifier: headunit" -H "X-Plex-Device-Name: headunit" -H "Accept: application/xml" "http://localhost:32500$p"
    echo
  done
  echo "===== settings files"
  ls -la "$HOME/.local/share/Plexamp/Settings" 2>&1
} > "$OUT" 2>&1
echo "Saved $OUT"
