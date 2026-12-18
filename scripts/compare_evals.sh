#!/bin/sh
# Compare a previous saved run with a newer one. Defaults: baseline, then the latest run.
set -e
cd "$(dirname "$0")/.."
PYTHON="${FRUSTRA_PYTHON:-python3}"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
exec "$PYTHON" evals/compare_runs.py "$@"
