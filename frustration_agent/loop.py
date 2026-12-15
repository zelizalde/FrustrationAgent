"""Tool list, parser, and critic.

The system prompt names the four tools. A model, or the demo parser when no
API key is set, returns the calls. execute_calls runs them. The critic
accepts an answer only when every cited residue is in the returned rows, the
class matches the cutoff, and a blank binding score stays blank.
"""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from frustration_agent.paths import TRANSCRIPTS, UBIQUITIN
from frustration_agent.tools import (
    DATASETS,
    compare_sites,
    frustration_class,
    lookup_residue,
    score_sequence,
    score_structure,
)

logger = logging.getLogger("residue-lookup")

TOOLS = {
    "lookup_residue": lookup_residue,
    "compare_sites": compare_sites,
    "score_structure": score_structure,
    "score_sequence": score_sequence,
}

COORDINATOR_INSTRUCTIONS = """
You are the coordinator. Do not answer the scientific question and do not
invent scores. Choose tool calls, or refuse the question.

Tools:
- lookup_residue(dataset, pdb_id, chain, residue, icode="")
- compare_sites(dataset, pdb_id, chain="")
- score_structure(pdb_id="", path="")
- score_sequence(sequence)

dataset must be casbench, allobench, allopockets, or cryptobench. Refuse any
other dataset or any request to train a model or edit a table.

Return only JSON, with no markdown:
{"action":"tools","calls":[{"tool":"lookup_residue","arguments":{}}]}
or
{"action":"refuse","reason":"..."}
""".strip()

CODER_INSTRUCTIONS = """
You are the coder. Write the explanation from the tool rows only. Do not add
a residue or a score that is not in those rows.

Frustration class: -1 or lower is 0, highly frustrated. 0.55 or higher is 2,
minimally frustrated. A score between the cutoffs is 1, neutral. On a
benchmark row the stored frustration_class comes from FrustrAI-Seq. If
frustraiseq is blank, the stored class is blank.

A blank pred_binding_score is absent. It is not zero. Say that the
probability is absent. If the lookup returns found false, cite no residue
and say it is not in the table.

Return only JSON, with no markdown:
{"citations":[{"dataset":"","pdb_id":"","chain_id":"","residue":0,"icode":"","site_label":"","tool":"frustraiseq","frustration_value":"","frustration_class":null,"pred_binding_score":""}],"text":"..."}

tool is frustraiseq or frustrampnn. Use an empty citations list when the
residue was not found.
""".strip()


def execute_calls(calls: list[dict]) -> list[dict]:
    results = []
    for call in calls:
        name = call.get("tool")
        if name not in TOOLS:
            results.append({"tool": name, "error": "tool is not available"})
            continue
        arguments = call.get("arguments") or {}
        try:
            result = TOOLS[name](**arguments)
        except TypeError as exc:
            result = {"ok": False, "error": str(exc)}
        results.append({"tool": name, "arguments": arguments, "result": result})
    return results


def _rows_from_results(results: list[dict]) -> list[dict]:
    rows = []
    for item in results:
        result = item.get("result")
        if not isinstance(result, dict):
            continue
        if result.get("found") is True and "pdb_id" in result and "groups" not in result:
            rows.append(result)
        for group in (result.get("groups") or {}).values():
            rows.extend(group)
        for residue in result.get("residues") or []:
            rows.append(residue)
    return rows


def _same_residue(citation: dict, row: dict) -> bool:
    if "dataset" in row and str(citation.get("dataset", "")).lower() != str(row["dataset"]).lower():
        return False
    pdb = citation.get("pdb_id", "")
    chain = citation.get("chain_id", citation.get("chain", ""))
    residue = citation.get("residue", citation.get("resnum"))
    icode = citation.get("icode", "")
    row_pdb = row.get("pdb_id", "")
    row_chain = row.get("chain_id", row.get("chain", ""))
    row_residue = row.get("residue", row.get("resnum"))
    row_icode = row.get("icode", "")
    return (
        str(pdb).lower() == str(row_pdb).lower()
        and str(chain) == str(row_chain)
        and int(residue) == int(row_residue)
        and str(icode) == str(row_icode)
    )


def _number(value) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _blank_score_contradicted(text: str) -> bool:
    lowered = text.lower()
    return bool(
        re.search(r"\b(probability|score)\b[^.`]{0,40}\b(is|of|equals|=)\s*0(\.0+)?\b", lowered)
        or "binding score is zero" in lowered
        or "probability is zero" in lowered
    )


def critic(answer: dict, results: list[dict]) -> dict:
    """Accept the answer only when its citations match the returned rows."""
    reasons = []
    text = str(answer.get("text", ""))
    citations = answer.get("citations") or []
    rows = _rows_from_results(results)
    not_found = any(isinstance(item.get("result"), dict) and item["result"].get("found") is False for item in results)
    if not_found and citations:
        reasons.append("the answer cites a residue the tool did not return")
    if not_found and "not in the table" not in text.lower() and "not found" not in text.lower():
        reasons.append("a missing residue must be reported as not in the table")
    for citation in citations:
        matches = [row for row in rows if _same_residue(citation, row)]
        if not matches:
            reasons.append(
                f"cited residue {citation.get('pdb_id')} {citation.get('chain_id')} "
                f"{citation.get('residue')} is not in the returned rows"
            )
            continue
        row = matches[0]
        tool = citation.get("tool")
        if tool not in {"frustrampnn", "frustraiseq"}:
            reasons.append("citation names a tool other than frustrampnn or frustraiseq")
            continue
        stored_value = row.get(tool, row.get("frustration_value"))
        if stored_value in (None, ""):
            reasons.append(f"{tool} has no value for the cited residue")
            continue
        claimed_value = _number(citation.get("frustration_value"))
        if claimed_value is None or abs(claimed_value - float(stored_value)) > 1e-4:
            reasons.append("cited frustration value does not match the returned row")
        expected = frustration_class(float(stored_value))
        claimed_class = citation.get("frustration_class")
        try:
            claimed_class = int(claimed_class)
        except (TypeError, ValueError):
            claimed_class = None
        if claimed_class != expected:
            reasons.append(f"class {claimed_class} does not match cutoff class {expected} for {tool}")
        if "pred_binding_score" in row and citation.get("pred_binding_score", "") != row["pred_binding_score"]:
            reasons.append("cited binding score does not match the returned row")
        if row.get("pred_binding_score", None) == "":
            says_absent = "absent" in text.lower() or "not available" in text.lower()
            if _blank_score_contradicted(text) or not says_absent:
                reasons.append("a blank binding score must stay blank and be called absent")
        if row.get("site_label") and citation.get("site_label") not in (None, "", row["site_label"]):
            reasons.append("cited site label does not match the returned row")
    decision = "accept" if not reasons else "reject"
    return {"decision": decision, "reasons": reasons}


def write_transcript(question: str, calls: list[dict], results: list[dict], answer: dict, review: dict) -> Path:
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = TRANSCRIPTS / f"{stamp}.json"
    path.write_text(
        json.dumps(
            {
                "question": question,
                "calls": calls,
                "results": results,
                "answer": answer,
                "critic": review,
            },
            indent=2,
        )
    )
    return path


def write_meeting(question: str, runs: list[dict], merge: dict, review: dict) -> Path:
    """Save two runs, the merged answer, and the critic's decision."""
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = TRANSCRIPTS / f"{stamp}-meeting.json"
    path.write_text(
        json.dumps(
            {"kind": "meeting", "question": question, "runs": runs, "merge": merge, "critic": review},
            indent=2,
        )
    )
    return path


def parse_json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the model response")
    return json.loads(text[start : end + 1])


def calls_from_question(question: str) -> dict:
    """Choose tool calls without a model. Used when no API key is configured."""
    text = question.strip()
    if text.startswith("{"):
        parsed = parse_json(text)
        if parsed.get("action") in {"tools", "refuse"}:
            return parsed
        if parsed.get("calls"):
            return {"action": "tools", "calls": parsed["calls"]}
    lowered = text.lower()
    if any(phrase in lowered for phrase in ("pdbbind", "train a model", "edit the table", "edit a table")):
        return {
            "action": "refuse",
            "reason": "This layer reads the four benchmark tables and scores structures or sequences. It does not train a model or edit a table.",
        }
    dataset = next((name for name in DATASETS if name in lowered), "")
    pdb_ids = re.findall(r"\b([0-9][a-z0-9]{3})\b", lowered)
    lettered = [item for item in pdb_ids if not item.isdigit()]
    pdb_id = lettered[0] if lettered else (pdb_ids[0] if pdb_ids else "")
    chain_match = re.search(r"\bchain\s+([a-z0-9]+)\b", lowered)
    chain = chain_match.group(1).upper() if chain_match else ""
    residue_match = re.search(r"\bresidue\s+(\d+)\b", lowered)
    sequence_match = re.search(r"\b([ACDEFGHIKLMNPQRSTVWY]{8,})\b", text.upper())
    calls = []
    if "ubiquitin" in lowered or pdb_id == "1ubq":
        calls.append({"tool": "score_structure", "arguments": {"path": str(UBIQUITIN)}})
    elif sequence_match and ("sequence" in lowered or "frustraiseq" in lowered or "frustrai-seq" in lowered):
        calls.append({"tool": "score_sequence", "arguments": {"sequence": sequence_match.group(1)}})
    elif "compare" in lowered and dataset and pdb_id:
        calls.append({"tool": "compare_sites", "arguments": {"dataset": dataset, "pdb_id": pdb_id, "chain": chain}})
    elif dataset and pdb_id and residue_match:
        calls.append(
            {
                "tool": "lookup_residue",
                "arguments": {
                    "dataset": dataset,
                    "pdb_id": pdb_id,
                    "chain": chain or "A",
                    "residue": int(residue_match.group(1)),
                    "icode": "",
                },
            }
        )
    elif pdb_id and any(word in lowered for word in ("score", "structure", "frustrampnn")):
        calls.append({"tool": "score_structure", "arguments": {"pdb_id": pdb_id}})
    elif dataset and pdb_id:
        calls.append({"tool": "compare_sites", "arguments": {"dataset": dataset, "pdb_id": pdb_id, "chain": chain}})
    if "compare" in lowered and dataset and pdb_id and not any(call["tool"] == "compare_sites" for call in calls):
        calls.append({"tool": "compare_sites", "arguments": {"dataset": dataset, "pdb_id": pdb_id, "chain": chain}})
    if not calls:
        return {
            "action": "refuse",
            "reason": "No API key is configured, and the question does not name a dataset, PDB id, residue, or sequence the demo parser can call. Paste coordinator JSON or set OPENAI_API_KEY.",
        }
    return {"action": "tools", "calls": calls}


def propose_calls(question: str) -> dict:
    """Ask the configured model which tools to call, or use the demo parser."""
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        return calls_from_question(question)
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
    body = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": COORDINATOR_INSTRUCTIONS},
            {"role": "user", "content": question},
        ],
    }
    request = urllib.request.Request(
        f"{base}/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = json.loads(response.read().decode())
    content = payload["choices"][0]["message"]["content"]
    return parse_json(content)
