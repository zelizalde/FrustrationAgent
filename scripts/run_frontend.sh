#!/bin/sh
# Serve the demo page on http://127.0.0.1:8766
cd "$(dirname "$0")/.."
PYTHON="${FRUSTRA_PYTHON:-python3}"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
exec "$PYTHON" frontend/server.py
