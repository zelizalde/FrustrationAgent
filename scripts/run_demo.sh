#!/bin/sh
# Replay the saved critic transcript, then score ubiquitin against the FireProt reference.
set -e
cd "$(dirname "$0")/.."
PYTHON="${FRUSTRA_PYTHON:-python3}"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
"$PYTHON" examples/replay_demo.py
"$PYTHON" examples/ubiquitin_demo.py
