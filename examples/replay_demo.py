"""Replay one saved transcript through the critic."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from frustration_agent.loop import critic  # noqa: E402
from frustration_agent.paths import REPLAY  # noqa: E402


def main() -> None:
    saved = json.loads(REPLAY.read_text())
    review = critic(saved["answer"], saved["results"])
    print(f"question: {saved['question']}")
    print(f"saved decision: {saved['critic']['decision']}")
    print(f"replay decision: {review['decision']}")
    if review["reasons"]:
        print("reasons:")
        for reason in review["reasons"]:
            print(f"- {reason}")
    if review["decision"] != "accept":
        sys.exit(1)


if __name__ == "__main__":
    main()
