"""Check the tool calls named by the prompt files.

The prompt text is what a model would see. The gold files are the answers,
and they are not part of the prompt. The held-out split is for a finished
system. Run it once at the end, three times if you are reporting a number,
and do not edit the tools to chase a held-out failure.

This runner checks the tools directly. A model comparison also needs an API
key and should call propose_calls three times per prompt.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from frustration_agent.loop import execute_calls  # noqa: E402

EVALS = Path(__file__).resolve().parent


def check(expect: dict, results: list[dict]) -> list[str]:
    reasons = []
    rows = []
    for item in results:
        result = item.get("result") or {}
        if "found" in result and result["found"] is not expect.get("found", result["found"]):
            reasons.append(f"{item['tool']} found {result['found']}")
        if "counts" in expect and "counts" in result and result.get("counts") != expect["counts"]:
            reasons.append(f"counts {result.get('counts')} != {expect['counts']}")
        if result.get("found") is True and "groups" not in result:
            rows.append(result)
    if "counts" in expect and not any("counts" in (item.get("result") or {}) for item in results):
        reasons.append("no site counts were returned")
    if "site_label" in expect and rows and rows[0].get("site_label") != expect["site_label"]:
        reasons.append(f"site label {rows[0].get('site_label')}")
    if "frustration_class" in expect and rows and str(rows[0].get("frustration_class")) != str(expect["frustration_class"]):
        reasons.append(f"class {rows[0].get('frustration_class')}")
    if "pred_binding_score_blank" in expect and rows:
        blank = rows[0].get("pred_binding_score", "") == ""
        if blank != expect["pred_binding_score_blank"]:
            reasons.append("binding score blank flag does not match")
    if expect.get("frustraiseq_blank") and rows and rows[0].get("frustraiseq", "") != "":
        reasons.append("frustraiseq was expected to be blank")
    return reasons


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("dev", "heldout"), default="dev")
    parser.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args()
    prompts = json.loads((EVALS / f"prompts_{args.split}.json").read_text())
    gold = json.loads((EVALS / f"gold_{args.split}.json").read_text())
    failed = 0
    for repeat in range(args.repeats):
        for prompt in prompts:
            item = gold[prompt["id"]]
            results = execute_calls(item["calls"])
            reasons = check(item["expect"], results)
            status = "ok" if not reasons else "fail"
            print(f"repeat {repeat + 1} {prompt['id']} {prompt['difficulty']} {status}")
            for reason in reasons:
                print(f"  {reason}")
            failed += int(bool(reasons))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
