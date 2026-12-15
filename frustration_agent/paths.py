"""Locations of the tables and models. The repository does not contain them.

Override any path with an environment variable when the files live somewhere
else. The defaults are the copies already on this machine.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = Path(os.environ.get("FRUSTRA_RUN", "/nfshome/zelizalde/frustra/runs/2026-11-04"))
DB = Path(
    os.environ.get(
        "FRUSTRA_DB",
        str(RUN / "joined" / "for_ryan_2026-11-30" / "residues.sqlite"),
    )
)
PDBS = RUN / "pdbs"
UBIQUITIN = Path(os.environ.get("FRUSTRA_UBIQUITIN", "/nfshome/zelizalde/frustraMPNN/example/1ubq.pdb"))
REFERENCE = Path(os.environ.get("FRUSTRA_REFERENCE", "/nfshome/zelizalde/frustra/smoke/1ubq_fireprot.csv"))
TRANSCRIPTS = Path(os.environ.get("FRUSTRA_TRANSCRIPTS", str(ROOT / "transcripts")))
REPLAY = ROOT / "examples" / "replay_11ba.json"
