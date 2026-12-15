#!/bin/sh
# Serve the demo page on http://127.0.0.1:8766
cd "$(dirname "$0")/.."
PYTHON="${FRUSTRA_PYTHON:-/nfshome/zelizalde/miniconda3/envs/frustra/bin/python}"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
exec "$PYTHON" frontend/server.py
