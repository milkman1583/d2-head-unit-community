#!/usr/bin/env bash
# Start the backend in the foreground for development, then open
# http://localhost:8080 in a browser. Ctrl+C to stop.
set -e
cd "$(dirname "$0")"
PY=python3
VENV="$HOME/.local/share/headunit/venv"
[ -x "$VENV/bin/python" ] && PY="$VENV/bin/python"
cd app
exec "$PY" -m uvicorn server:app --host 0.0.0.0 --port "${PORT:-8080}" --reload
