#!/bin/sh
# Run the development prompts three times and save the outputs.
set -e
cd "$(dirname "$0")/.."
PYTHON="${FRUSTRA_PYTHON:-python3}"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
exec "$PYTHON" evals/run_evals.py --split dev --repeats 3 "$@"
