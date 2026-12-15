"""Score the ubiquitin example and compare it with the saved FireProt values."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from frustration_agent.paths import UBIQUITIN  # noqa: E402
from frustration_agent.tools import reference_wildtype, score_structure  # noqa: E402


def main() -> None:
    reference = reference_wildtype()
    scored = score_structure(path=str(UBIQUITIN))
    if not scored.get("ok"):
        print(scored.get("error", "scoring failed"))
        sys.exit(1)
    errors = []
    for residue in scored["residues"]:
        expected = reference[residue["position"]]
        errors.append(abs(residue["frustrampnn"] - expected))
    mae = sum(errors) / len(errors)
    print(f"residues: {len(scored['residues'])}")
    print(f"reference residues: {len(reference)}")
    print(f"mean absolute error: {mae}")
    print(f"position 0 wild-type: {scored['residues'][0]['frustrampnn']}")
    if len(scored["residues"]) != 76 or len(reference) != 76 or mae > 1e-6:
        sys.exit(1)
    print("ubiquitin check matched the saved FireProt wild-type scores")


if __name__ == "__main__":
    main()
