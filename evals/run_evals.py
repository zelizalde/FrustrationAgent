"""Run the development or held-out prompts and save the outputs.

The development split is the one to use while editing. The held-out split
stays unused until the edits are finished. Each saved file is one run of the
current system. Compare two files with evals/compare_runs.py.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evals.harness import RUNS, run_split  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("dev", "heldout"), default="dev")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--arm", default="", help="Name this run so it can be compared with other arms.")
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    if args.repeats < 1:
        raise SystemExit("repeats must be at least 1")
    report = run_split(args.split, args.repeats, arm=args.arm)
    failed = [record for record in report["records"] if not record["ok"]]
    for record in report["records"]:
        status = "ok" if record["ok"] else "fail"
        print(
            f"repeat {record['repeat']} {record['id']} {record['difficulty']} "
            f"steps {record['steps']} detail {record['detail']} tokens {record['tokens']} "
            f"{record['seconds']:.4f}s {status}"
        )
        for reason in record["reasons"]:
            print(f"  {reason}")
    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = Path(args.out) if args.out else RUNS / f"{stamp}.json"
    payload = json.dumps(report, indent=2) + "\n"
    path.write_text(payload)
    print(f"wrote {path}")
    if args.arm:
        arm_path = RUNS / "arms" / f"{args.arm}.json"
        arm_path.parent.mkdir(parents=True, exist_ok=True)
        arm_path.write_text(payload)
        print(f"wrote {arm_path}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
