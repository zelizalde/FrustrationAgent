"""Compare eval runs.

Two files compare the previous run with the new one. Three or more files
are arms: the first is the control, and each later file is one change.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evals.harness import BASELINE, RUNS, compare_arms, compare_runs, format_report  # noqa: E402


def latest_run() -> Path:
    saved = sorted(path for path in RUNS.glob("*.json") if path.name != "baseline.json")
    if not saved:
        raise SystemExit("no saved run to compare. Run scripts/run_evals.sh first.")
    return saved[-1]


def load_run(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"run is missing: {path}")
    run = json.loads(path.read_text())
    run.setdefault("arm", path.stem)
    return run


def main() -> None:
    arguments = [Path(argument) for argument in sys.argv[1:]]
    if not arguments:
        arguments = [BASELINE, latest_run()]
    elif len(arguments) == 1:
        arguments = [BASELINE, arguments[0]]
    runs = [load_run(path) for path in arguments]
    for path, run in zip(arguments, runs):
        print(f"{run.get('arm', path.stem)} {path}")
    if len(runs) == 2:
        report = compare_runs(runs[0], runs[1])
    else:
        report = compare_arms(runs)
    print(format_report(report))
    if report["regressed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
