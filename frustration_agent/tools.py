"""Site comparison and scoring tools.

compare_sites and lookup_residue read the indexed tables. score_structure
and score_sequence call the existing FrustraMPNN and FrustrAI-Seq models and
do not write benchmark tables. Frustration class uses the project cutoffs:
-1 or lower is highly frustrated (0), 0.55 or higher is minimally frustrated
(2), and everything between is neutral (1).
"""

from __future__ import annotations

import contextlib
import io
import logging
import os
import sqlite3
import sys
from pathlib import Path

from frustration_agent.paths import DB, PDBS, REFERENCE, RUN, UBIQUITIN

logger = logging.getLogger("residue-lookup")

DATASETS = ("casbench", "allobench", "allopockets", "cryptobench")
MAX_SEQ = 512
ALPHABET = set("ACDEFGHIKLMNPQRSTVWY")
FIELDS = (
    "dataset",
    "pdb_id",
    "chain_id",
    "residue",
    "icode",
    "site_label",
    "model_name",
    "pred_binding_score",
    "protein_id",
    "entry_id",
    "wildtype",
    "frustrampnn",
    "frustraiseq",
    "frustration_class",
)
SITE_GROUPS = {
    "casbench": ("allosteric", "catalytic", "both"),
    "allobench": ("allosteric", "active", "both"),
    "allopockets": ("allosteric",),
    "cryptobench": ("cryptic", "noncryptic", "both"),
}
ALLOWED_STRUCTURES = (PDBS.resolve(), UBIQUITIN.parent.resolve())

_mpnn = None
_seq_model = None


def frustration_class(score: float) -> int:
    if score <= -1:
        return 0
    if score >= 0.55:
        return 2
    return 1


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _row(record: sqlite3.Row) -> dict:
    return {field: record[field] for field in FIELDS}


def lookup_residue(dataset: str, pdb_id: str, chain: str, residue: int, icode: str = "") -> dict:
    """Return the stored row for one residue."""
    dataset_key = dataset.strip().lower()
    if dataset_key not in DATASETS:
        return {
            "found": False,
            "error": "dataset must be casbench, allobench, allopockets, or cryptobench",
        }
    if not DB.exists():
        logger.error("residue index is missing at %s", DB)
        return {"found": False, "error": "residue index is not built"}
    query = (
        "SELECT "
        + ", ".join(FIELDS)
        + " FROM residue WHERE dataset=? AND pdb_id=? AND chain_id=? AND residue=? AND icode=?"
    )
    with connect() as connection:
        record = connection.execute(
            query,
            (dataset_key, pdb_id.strip().lower(), chain, int(residue), icode),
        ).fetchone()
    if record is None:
        return {
            "found": False,
            "dataset": dataset_key,
            "pdb_id": pdb_id.strip().lower(),
            "chain_id": chain,
            "residue": int(residue),
            "icode": icode,
        }
    result = {"found": True}
    result.update(_row(record))
    return result


def compare_sites(dataset: str, pdb_id: str, chain: str = "") -> dict:
    """Return labeled site residues for one structure. Rest residues are omitted."""
    dataset_key = dataset.strip().lower()
    if dataset_key not in DATASETS:
        return {
            "found": False,
            "error": "dataset must be casbench, allobench, allopockets, or cryptobench",
        }
    pdb_key = pdb_id.strip().lower()
    chain_key = chain.strip()
    if not DB.exists():
        logger.error("residue index is missing at %s", DB)
        return {"found": False, "error": "residue index is not built"}
    groups = {label: [] for label in SITE_GROUPS[dataset_key]}
    with connect() as connection:
        present = connection.execute(
            "SELECT COUNT(*) FROM residue WHERE dataset=? AND pdb_id=?",
            (dataset_key, pdb_key),
        ).fetchone()[0]
        if present == 0:
            return {"found": False, "dataset": dataset_key, "pdb_id": pdb_key, "chain_id": chain_key}
        query = (
            "SELECT "
            + ", ".join(FIELDS)
            + " FROM residue WHERE dataset=? AND pdb_id=? AND site_label!='rest'"
        )
        parameters: list = [dataset_key, pdb_key]
        if chain_key:
            query += " AND chain_id=?"
            parameters.append(chain_key)
        query += " ORDER BY chain_id, residue, icode"
        for record in connection.execute(query, parameters):
            label = record["site_label"]
            groups.setdefault(label, [])
            groups[label].append(_row(record))
    return {
        "found": True,
        "dataset": dataset_key,
        "pdb_id": pdb_key,
        "chain_id": chain_key,
        "groups": groups,
        "counts": {label: len(rows) for label, rows in groups.items()},
    }


def _prepare_cuda() -> None:
    current = os.environ.get("LD_LIBRARY_PATH", "")
    parts = [part for part in current.split(":") if part and "/cuda/compat" not in part]
    preferred = "/usr/lib/x86_64-linux-gnu"
    if preferred not in parts:
        parts.insert(0, preferred)
    os.environ["LD_LIBRARY_PATH"] = ":".join(parts)


def _select_visible_gpu() -> None:
    """Choose a free GPU before torch is imported. An existing choice is kept."""
    if os.environ.get("CUDA_VISIBLE_DEVICES"):
        return
    try:
        import subprocess

        report = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"],
            text=True,
            timeout=15,
        )
    except Exception as exc:  # noqa: BLE001
        logger.info("gpu query failed: %s", exc)
        return
    for line in report.splitlines():
        index, used = [part.strip() for part in line.split(",")]
        if int(used) < 2000:
            os.environ["CUDA_VISIBLE_DEVICES"] = index
            return


def _device() -> str:
    _prepare_cuda()
    _select_visible_gpu()
    import torch

    if torch.cuda.is_available():
        return "cuda"
    return "cpu"


def _mpnn_model():
    global _mpnn
    if _mpnn is None:
        sys.path.insert(0, str(RUN))
        from pipeline import load_model

        device = _device()
        logger.info("loading FrustraMPNN on %s", device)
        with contextlib.redirect_stdout(sys.stderr):
            _mpnn = load_model(device)
    return _mpnn


def resolve_structure(pdb_id: str = "", path: str = "") -> Path:
    if path:
        candidate = Path(path).expanduser().resolve()
        if not any(candidate == root or root in candidate.parents for root in ALLOWED_STRUCTURES):
            raise ValueError("structure path is outside the project structure directories")
        if not candidate.is_file():
            raise ValueError(f"structure file is missing: {candidate.name}")
        return candidate
    pdb_key = pdb_id.strip().lower()
    if len(pdb_key) != 4 or not pdb_key.isalnum():
        raise ValueError("pdb_id must be a four-character PDB id, or pass a project structure path")
    candidate = (PDBS / f"{pdb_key}.pdb").resolve()
    if not candidate.is_file():
        raise ValueError(f"no downloaded structure for {pdb_key}")
    return candidate


def score_structure(pdb_id: str = "", path: str = "") -> dict:
    """Score one structure with FrustraMPNN. Does not write a benchmark table."""
    try:
        structure = resolve_structure(pdb_id, path)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    sys.path.insert(0, str(RUN))
    from pipeline import index_chain, wildtype_rows

    model = _mpnn_model()
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        scored = wildtype_rows(model, structure)
    if captured.getvalue():
        logger.info("frustrampnn stdout: %s", captured.getvalue()[:400])
    by_chain: dict[str, list[dict]] = {}
    for chain in {row["chain"] for row in scored}:
        by_chain[chain] = index_chain(structure, chain)
    residues = []
    for row in scored:
        indexed = next(
            (item for item in by_chain.get(row["chain"], []) if int(item["position"]) == int(row["position"])),
            None,
        )
        value = float(row["frustration_pred"])
        residues.append(
            {
                "chain": row["chain"],
                "position": int(row["position"]),
                "resnum": None if indexed is None else int(indexed["resnum"]),
                "icode": "" if indexed is None else indexed["icode"],
                "wildtype": row["wildtype"],
                "frustrampnn": value,
                "frustration_class": frustration_class(value),
                "tool": "frustrampnn",
            }
        )
    return {
        "ok": True,
        "pdb_id": pdb_id.strip().lower(),
        "path": str(structure),
        "tool": "frustrampnn",
        "residues": residues,
    }


def _sequence_model():
    global _seq_model
    if _seq_model is None:
        package = RUN / "models" / "FrustrAI-Seq-current" / "src"
        sys.path.insert(0, str(package))
        from frustraiseq import FrustrAISeq

        logger.info("loading FrustrAI-Seq")
        with contextlib.redirect_stdout(sys.stderr):
            _seq_model = FrustrAISeq.from_pretrained("leuschj/FrustrAI-Seq", verbose=False)
    return _seq_model


def score_sequence(sequence: str) -> dict:
    """Score one sequence with FrustrAI-Seq. Chains longer than 512 are refused."""
    text = "".join(sequence.split()).upper()
    if not text:
        return {"ok": False, "error": "sequence is empty"}
    if len(text) > MAX_SEQ:
        return {
            "ok": False,
            "error": "sequence is longer than 512 residues, so FrustrAI-Seq was not run",
            "length": len(text),
        }
    bad = sorted({letter for letter in text if letter not in ALPHABET})
    if bad:
        return {"ok": False, "error": f"sequence contains letters outside the scored alphabet: {''.join(bad)}"}
    model = _sequence_model()
    device = _device()
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        frame = model.predict({"query": text}, batch_size=1, device=device)
    if captured.getvalue():
        logger.info("frustraiseq stdout: %s", captured.getvalue()[:400])
    residues = []
    for index, record in enumerate(frame.itertuples(index=False)):
        value = float(record.frustration_index)
        residues.append(
            {
                "index": index,
                "residue": text[index] if index < len(text) else str(record.residue),
                "frustraiseq": value,
                "frustration_class": frustration_class(value),
                "model_class": int(record.frustration_class),
                "tool": "frustraiseq",
            }
        )
    if len(residues) != len(text):
        return {"ok": False, "error": f"model returned {len(residues)} residues for a sequence of {len(text)}"}
    return {"ok": True, "length": len(text), "tool": "frustraiseq", "residues": residues}


def reference_wildtype() -> dict[int, float]:
    """Wild-type FrustraMPNN values from the saved ubiquitin FireProt run."""
    import csv

    values = {}
    with REFERENCE.open() as handle:
        for row in csv.DictReader(handle):
            if row["wildtype"] == row["mutation"]:
                values[int(row["position"])] = float(row["frustration_pred"])
    return values
