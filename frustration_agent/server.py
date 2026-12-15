"""MCP server for residue lookup, site comparison, and scoring.

Logs go to stderr because this process speaks MCP on stdout.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

if __name__ == "__main__" and __package__ in {None, ""}:
    from frustration_agent.server import main

    main()
    raise SystemExit

from mcp.server import MCPServer

from frustration_agent.tools import compare_sites as compare_site_rows
from frustration_agent.tools import lookup_residue as lookup_one_residue
from frustration_agent.tools import score_sequence as score_one_sequence
from frustration_agent.tools import score_structure as score_one_structure

server = MCPServer("residue-lookup")


@server.tool(
    description=(
        "Look up one residue in the scored CASBench, AlloBench, AlloPockets, "
        "or CryptoBench tables. Returns the stored site label, UniProt protein "
        "id, dataset entry id, wild-type amino acid, FrustraMPNN index, "
        "FrustrAI-Seq index, and frustration class. pred_binding_score is the "
        "stored LBS-pLM probability. A blank pred_binding_score means that "
        "probability was not available. It is not zero. A blank frustraiseq "
        "means the chain is longer than 512 residues. frustration_class is "
        "0 highly frustrated, 1 neutral, or 2 minimally frustrated. "
        "The tool returns found false when the residue is not in the table."
    )
)
def lookup_residue(dataset: str, pdb_id: str, chain: str, residue: int, icode: str = "") -> dict:
    """Return the stored row for one residue."""
    return lookup_one_residue(dataset, pdb_id, chain, residue, icode)


@server.tool(
    description=(
        "Return the labeled site residues for one structure in CASBench, "
        "AlloBench, AlloPockets, or CryptoBench. Rest residues are omitted. "
        "CASBench groups are allosteric, catalytic, and both. AlloBench groups "
        "are allosteric, active, and both. AlloPockets has allosteric only. "
        "CryptoBench groups are cryptic, noncryptic, and both. Each residue "
        "has the same stored fields as lookup_residue. A blank "
        "pred_binding_score was not available. It is not zero."
    )
)
def compare_sites(dataset: str, pdb_id: str, chain: str = "") -> dict:
    """Return labeled site residues for one structure."""
    return compare_site_rows(dataset, pdb_id, chain)


@server.tool(
    description=(
        "Score one downloaded structure with FrustraMPNN using the FireProt "
        "checkpoint. Pass a four-character pdb_id already in the project "
        "structure cache, or the ubiquitin example path. Returns the wild-type "
        "frustration index and class for each residue. Class 0 is highly "
        "frustrated (-1 or lower), 1 is neutral, and 2 is minimally frustrated "
        "(0.55 or higher). This does not write or replace a benchmark table."
    )
)
def score_structure(pdb_id: str = "", path: str = "") -> dict:
    """Score one structure with FrustraMPNN."""
    return score_one_structure(pdb_id, path)


@server.tool(
    description=(
        "Score one amino-acid sequence with FrustrAI-Seq. Sequences longer "
        "than 512 residues are refused and are not scored. Returns the "
        "frustration index and class for each position. Class 0 is highly "
        "frustrated (-1 or lower), 1 is neutral, and 2 is minimally frustrated "
        "(0.55 or higher). This does not write a benchmark table."
    )
)
def score_sequence(sequence: str) -> dict:
    """Score one sequence with FrustrAI-Seq."""
    return score_one_sequence(sequence)


@server.resource(
    "frustra://cutoffs",
    name="frustration_cutoffs",
    description="Frustration class cutoffs used by the scoring tools.",
    mime_type="text/plain",
)
def frustration_cutoffs() -> str:
    return (
        "FrustraMPNN and FrustrAI-Seq use the same class cutoffs. "
        "A score of -1 or lower is highly frustrated, class 0. "
        "A score of 0.55 or higher is minimally frustrated, class 2. "
        "Every score between those cutoffs is neutral, class 1. "
        "A blank LBS-pLM pred_binding_score means the probability was not "
        "available. It is not zero. A blank frustraiseq value means the chain "
        "is longer than 512 residues.\n"
    )


@server.prompt(description="Explain one stored residue from the benchmark tables.")
def explain_residue(dataset: str, pdb_id: str, chain: str, residue: int) -> str:
    return (
        f"Call lookup_residue for dataset {dataset}, PDB {pdb_id}, chain {chain}, "
        f"residue {residue}. Report the site label, the frustration tool that has "
        "a value, the frustration class, and the LBS-pLM binding probability. "
        "Class 0 is highly frustrated (-1 or lower), 1 is neutral, and 2 is "
        "minimally frustrated (0.55 or higher). If pred_binding_score is blank, "
        "say the probability is absent. Do not treat a blank as zero. If the "
        "tool returns found false, say the residue is not in the table."
    )


@server.prompt(description="Compare the labeled site classes on one structure.")
def compare_site_classes(dataset: str, pdb_id: str) -> str:
    return (
        f"Call compare_sites for dataset {dataset} and PDB {pdb_id}. Summarize "
        "the residue counts in each returned group. Cite only residues that are "
        "in the tool result. A blank pred_binding_score is absent, not zero."
    )


@server.prompt(description="Score one structure with FrustraMPNN.")
def score_a_structure(pdb_id: str) -> str:
    return (
        f"Call score_structure for PDB {pdb_id}. Report the wild-type FrustraMPNN "
        "index and class. Class 0 is highly frustrated (-1 or lower), 1 is "
        "neutral, and 2 is minimally frustrated (0.55 or higher). Do not describe "
        "the result as a FrustrAI-Seq score."
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
