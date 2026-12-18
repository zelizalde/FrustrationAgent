"""Run the fixed prompt set and compare a new run with a previous one.

The prompt text is what the agent sees. The gold files are the answers, and
they are not part of the prompt. A saved run records the calls, the step
count, the time, and the values that came back, so a later run can be set
beside it.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from frustration_agent.loop import (
    COORDINATOR_INSTRUCTIONS,
    calls_from_question,
    critic,
    execute_calls,
    frustration_class,
)

CLASS_WORDS = {0: "highly frustrated", 1: "neutral", 2: "minimally frustrated"}

EVALS = Path(__file__).resolve().parent
RUNS = EVALS / "runs"
BASELINE = RUNS / "baseline.json"


def load_split(split: str) -> tuple[list[dict], dict]:
    prompts = json.loads((EVALS / f"prompts_{split}.json").read_text())
    gold = json.loads((EVALS / f"gold_{split}.json").read_text())
    return prompts, gold


def summarize(proposal: dict, results: list[dict]) -> dict:
    summary = {
        "action": proposal.get("action"),
        "tools": [call.get("tool") for call in proposal.get("calls") or []],
    }
    for item in results:
        result = item.get("result") or {}
        if result.get("found") is False and "found" not in summary:
            summary["found"] = False
        if result.get("found") is True and "groups" not in result:
            summary["found"] = True
            summary["site_label"] = result.get("site_label")
            summary["frustration_class"] = result.get("frustration_class")
            summary["pred_binding_score"] = result.get("pred_binding_score")
            summary["frustraiseq"] = result.get("frustraiseq")
            summary["frustrampnn"] = result.get("frustrampnn")
            summary["pred_binding_score_blank"] = result.get("pred_binding_score", "") == ""
            summary["frustraiseq_blank"] = result.get("frustraiseq", "") == ""
        if "counts" in result:
            summary["found"] = result.get("found")
            summary["counts"] = result["counts"]
        if result.get("ok") is False:
            summary["tool_ok"] = False
            summary["error"] = result.get("error")
            if "length" in result:
                summary["length"] = result["length"]
        residues = result.get("residues")
        if isinstance(residues, list) and residues:
            summary["residue_count"] = len(residues)
            summary["tool_ok"] = result.get("ok", True)
            if "frustrampnn" in residues[0]:
                summary["first_frustrampnn"] = residues[0]["frustrampnn"]
                summary["first_class"] = residues[0]["frustration_class"]
            if "frustraiseq" in residues[0]:
                summary["length"] = result.get("length", len(residues))
                summary["first_frustraiseq"] = residues[0]["frustraiseq"]
                summary["first_class"] = residues[0]["frustration_class"]
    return summary


def check(expect: dict, proposal: dict, results: list[dict]) -> list[str]:
    reasons = []
    if expect.get("action") == "refuse":
        if proposal.get("action") != "refuse":
            reasons.append("the question was not refused")
        if proposal.get("calls"):
            reasons.append("a refused question still selected a tool")
        return reasons
    if proposal.get("action") != "tools":
        reasons.append(f"action was {proposal.get('action')}")
        return reasons
    if "tools" in expect:
        actual = [call.get("tool") for call in proposal.get("calls") or []]
        if actual != expect["tools"]:
            reasons.append(f"tools {actual} != {expect['tools']}")
    rows = []
    for item in results:
        result = item.get("result") or {}
        if "found" in result and result["found"] is not expect.get("found", result["found"]):
            reasons.append(f"{item.get('tool')} found {result['found']}")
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
    if "frustraiseq_blank" in expect and rows:
        blank = rows[0].get("frustraiseq", "") == ""
        if blank != expect["frustraiseq_blank"]:
            reasons.append("frustraiseq blank flag does not match")
    if expect.get("tool_ok") is False and not any((item.get("result") or {}).get("ok") is False for item in results):
        reasons.append("the scoring tool was not refused")
    if "length" in expect:
        lengths = [(item.get("result") or {}).get("length") for item in results]
        if expect["length"] not in lengths:
            reasons.append(f"length {lengths} does not include {expect['length']}")
    if "residue_count" in expect:
        counts = [
            len((item.get("result") or {}).get("residues") or [])
            for item in results
            if (item.get("result") or {}).get("residues")
        ]
        if expect["residue_count"] not in counts:
            reasons.append(f"residue count {counts} does not include {expect['residue_count']}")
    if "first_frustrampnn" in expect:
        values = [
            (item.get("result") or {})["residues"][0]["frustrampnn"]
            for item in results
            if (item.get("result") or {}).get("residues")
        ]
        if not values or abs(float(values[0]) - float(expect["first_frustrampnn"])) > 1e-4:
            reasons.append("first FrustraMPNN value does not match the ubiquitin reference")
    if "first_frustraiseq" in expect:
        values = [
            (item.get("result") or {})["residues"][0]["frustraiseq"]
            for item in results
            if (item.get("result") or {}).get("residues")
        ]
        if not values or abs(float(values[0]) - float(expect["first_frustraiseq"])) > 1e-4:
            reasons.append("first FrustrAI-Seq value does not match the saved peptide")
    return reasons


def estimate_tokens(*parts: str) -> int:
    """Rough token count for the prompt and the answer. It is not a provider bill."""
    text = "\n".join(part for part in parts if part)
    return max(1, (len(text) + 3) // 4)


def write_answer(question: str, proposal: dict, results: list[dict]) -> dict:
    """Write a short answer from the tool rows and count the facts in it.

    The critic decides whether that answer stays inside the rows. Detail is
    the number of facts the answer states.
    """
    if proposal.get("action") == "refuse":
        text = str(proposal.get("reason") or "The request was refused.")
        return _finish(question, text, [], 1, {"text": text, "citations": []}, results)

    sentences = []
    citations = []
    facts = []
    not_found = False
    for item in results:
        result = item.get("result") or {}
        if result.get("found") is False:
            not_found = True
        if result.get("found") is True and "groups" not in result and "pdb_id" in result:
            sentence, cited, row_facts = _lookup_sentence(result)
            sentences.append(sentence)
            citations.extend(cited)
            facts.extend(row_facts)
        if "counts" in result:
            pieces = [f"{count} {label}" for label, count in result["counts"].items()]
            sentences.append("The labeled site counts are " + ", ".join(pieces) + ".")
            facts.extend(result["counts"])
        if result.get("ok") is False:
            sentences.append(str(result.get("error") or "The scoring tool was refused."))
            facts.append("refused")
        residues = result.get("residues") or []
        if residues and "frustrampnn" in residues[0]:
            sentence, cited, row_facts = _structure_sentence(residues)
            sentences.append(sentence)
            citations.extend(cited)
            facts.extend(row_facts)
        elif residues and "frustraiseq" in residues[0]:
            first = residues[0]
            klass = int(first["frustration_class"])
            sentences.append(
                f"The sequence has {len(residues)} residues. "
                f"The first FrustrAI-Seq value is {first['frustraiseq']}, "
                f"class {klass}, {CLASS_WORDS[klass]}."
            )
            facts.extend(["length", "value", "class"])
    if not_found:
        sentences.append("The residue is not in the table.")
        facts.append("missing")
    if not sentences:
        sentences.append("No tool returned a result.")
        facts.append("empty")
    text = " ".join(sentences)
    return _finish(question, text, facts, len(facts), {"text": text, "citations": citations}, results)


def _lookup_sentence(row: dict) -> tuple[str, list[dict], list[str]]:
    pdb = row.get("pdb_id", "")
    chain = row.get("chain_id", row.get("chain", ""))
    residue = row.get("residue", row.get("resnum"))
    where = f"{row.get('dataset', '')} {pdb} chain {chain} residue {residue}".strip()
    facts = []
    if row.get("site_label"):
        where += f" is {row['site_label']}"
        facts.append("site")
    tool = ""
    value = ""
    if row.get("frustraiseq") not in (None, ""):
        tool, value = "frustraiseq", row["frustraiseq"]
    elif row.get("frustrampnn") not in (None, ""):
        tool, value = "frustrampnn", row["frustrampnn"]
    if tool:
        klass = frustration_class(float(value))
        sentence = f"{where} has {tool} {value}. That is class {klass}, {CLASS_WORDS[klass]}."
        facts.extend(["value", "class"])
        citation = {
            "dataset": row.get("dataset", ""),
            "pdb_id": pdb,
            "chain_id": chain,
            "residue": residue,
            "icode": row.get("icode", ""),
            "site_label": row.get("site_label", ""),
            "tool": tool,
            "frustration_value": value,
            "frustration_class": klass,
            "pred_binding_score": row.get("pred_binding_score", ""),
        }
    else:
        sentence = f"{where} has no stored frustration index."
        facts.append("no-index")
        citation = None
    if "pred_binding_score" in row:
        if row.get("pred_binding_score", "") == "":
            sentence += " The binding probability is absent."
            facts.append("binding-absent")
        else:
            sentence += f" The binding probability is {row['pred_binding_score']}."
            facts.append("binding")
    return sentence, [] if citation is None else [citation], facts


def _structure_sentence(residues: list[dict]) -> tuple[str, list[dict], list[str]]:
    first = residues[0]
    klass = int(first["frustration_class"])
    sentence = (
        f"The structure has {len(residues)} residues. "
        f"The first FrustraMPNN value is {first['frustrampnn']}, "
        f"class {klass}, {CLASS_WORDS[klass]}."
    )
    citation = {
        "pdb_id": "",
        "chain_id": first.get("chain", ""),
        "residue": first["resnum"] if first.get("resnum") is not None else first.get("position"),
        "icode": first.get("icode", ""),
        "tool": "frustrampnn",
        "frustration_value": first["frustrampnn"],
        "frustration_class": klass,
    }
    return sentence, [citation], ["residues", "value", "class"]


def _finish(question: str, text: str, facts: list, detail: int, answer: dict, results: list[dict]) -> dict:
    review = critic(answer, results)
    grounded = review["decision"] == "accept"
    tokens = estimate_tokens(COORDINATOR_INSTRUCTIONS, question, text)
    return {
        "text": text,
        "citations": answer.get("citations") or [],
        "detail": detail,
        "facts": facts,
        "grounded": grounded,
        "critic": review,
        "tokens": tokens,
        "token_source": "estimate",
    }


def run_split(split: str, repeats: int, arm: str = "") -> dict:
    prompts, gold = load_split(split)
    records = []
    for repeat in range(1, repeats + 1):
        for prompt in prompts:
            started = time.perf_counter()
            proposal = calls_from_question(prompt["prompt"])
            results = []
            if proposal.get("action") == "tools":
                results = execute_calls(proposal.get("calls") or [])
            reasons = check(gold[prompt["id"]], proposal, results)
            written = write_answer(prompt["prompt"], proposal, results)
            if not written["grounded"]:
                reasons.extend(written["critic"]["reasons"])
            seconds = time.perf_counter() - started
            records.append(
                {
                    "id": prompt["id"],
                    "difficulty": prompt["difficulty"],
                    "tasks": prompt["tasks"],
                    "repeat": repeat,
                    "ok": not reasons,
                    "reasons": reasons,
                    "steps": len(proposal.get("calls") or []),
                    "seconds": round(seconds, 6),
                    "tokens": written["tokens"],
                    "token_source": written["token_source"],
                    "detail": written["detail"],
                    "grounded": written["grounded"],
                    "answer": written["text"],
                    "summary": summarize(proposal, results),
                }
            )
    return {"split": split, "repeats": repeats, "arm": arm, "token_source": "estimate", "records": records}


def compare_runs(previous: dict, current: dict) -> dict:
    """Pair records by prompt id and repeat. Report what changed."""
    def key(record: dict) -> tuple:
        return (record["id"], record["repeat"])

    old = {key(record): record for record in previous["records"]}
    new = {key(record): record for record in current["records"]}
    improved = []
    regressed = []
    changed = []
    same = 0
    for item in sorted(set(old) | set(new)):
        before = old.get(item)
        after = new.get(item)
        prompt_id = item[0]
        if before is None or after is None:
            changed.append({"id": prompt_id, "repeat": item[1], "note": "present on only one side"})
            continue
        facts_changed = (
            before["summary"] != after["summary"]
            or before["steps"] != after["steps"]
            or before.get("tokens") != after.get("tokens")
            or before.get("detail") != after.get("detail")
            or before.get("grounded") != after.get("grounded")
            or before.get("answer") != after.get("answer")
        )
        if before["ok"] and not after["ok"]:
            regressed.append(prompt_id)
        elif after["ok"] and not before["ok"]:
            improved.append(prompt_id)
        elif facts_changed:
            changed.append(
                {
                    "id": prompt_id,
                    "repeat": item[1],
                    "steps": [before["steps"], after["steps"]],
                    "before": before["summary"],
                    "after": after["summary"],
                }
            )
        else:
            same += 1
    old_time = _mean_seconds(previous["records"])
    new_time = _mean_seconds(current["records"])
    return {
        "same": same,
        "improved": sorted(set(improved)),
        "regressed": sorted(set(regressed)),
        "changed": changed,
        "mean_seconds": [old_time, new_time],
        "mean_tokens": [_mean_field(previous["records"], "tokens"), _mean_field(current["records"], "tokens")],
        "mean_detail": [_mean_field(previous["records"], "detail"), _mean_field(current["records"], "detail")],
    }


def compare_arms(runs: list[dict]) -> dict:
    """Compare more than two named runs. The first run is the control."""
    names = [run.get("arm") or f"arm{index + 1}" for index, run in enumerate(runs)]
    indexes = [{(record["id"], record["repeat"]): record for record in run["records"]} for run in runs]
    keys = sorted(set().union(*(set(index) for index in indexes)))
    rows = []
    regressed = []
    for key in keys:
        cells = [index.get(key) for index in indexes]
        control = cells[0]
        if control is not None and any(cell is not None and control["ok"] and not cell["ok"] for cell in cells[1:]):
            regressed.append(key[0])
        rows.append({"id": key[0], "repeat": key[1], "cells": cells})
    return {
        "arms": names,
        "rows": rows,
        "regressed": sorted(set(regressed)),
        "mean_seconds": [_mean_seconds(run["records"]) for run in runs],
        "mean_tokens": [_mean_field(run["records"], "tokens") for run in runs],
        "mean_detail": [_mean_field(run["records"], "detail") for run in runs],
    }


def _mean_seconds(records: list[dict]) -> float:
    if not records:
        return 0.0
    return round(sum(record["seconds"] for record in records) / len(records), 6)


def _mean_field(records: list[dict], field: str) -> float:
    values = [record[field] for record in records if record.get(field) is not None]
    if not values:
        return 0.0
    return round(sum(values) / len(values), 3)


def _cell(record: dict | None) -> str:
    if record is None:
        return "missing"
    mark = "ok" if record["ok"] else "fail"
    return f"{mark} steps {record['steps']} detail {record.get('detail', 0)} tokens {record.get('tokens', 0)}"


def format_report(report: dict) -> str:
    if "arms" in report:
        return _format_arms(report)
    lines = [
        f"same {report['same']}",
        f"improved {len(report['improved'])}",
        f"regressed {len(report['regressed'])}",
        f"changed {len(report['changed'])}",
        f"mean seconds {report['mean_seconds'][0]} -> {report['mean_seconds'][1]}",
        f"mean tokens {report['mean_tokens'][0]} -> {report['mean_tokens'][1]}",
        f"mean detail {report['mean_detail'][0]} -> {report['mean_detail'][1]}",
    ]
    for prompt_id in report["improved"]:
        lines.append(f"  improved {prompt_id}")
    for prompt_id in report["regressed"]:
        lines.append(f"  regressed {prompt_id}")
    for item in report["changed"]:
        if "note" in item:
            lines.append(f"  {item['id']} repeat {item['repeat']}: {item['note']}")
        else:
            lines.append(
                f"  {item['id']} repeat {item['repeat']}: steps {item['steps'][0]} -> {item['steps'][1]}"
            )
    return "\n".join(lines)


def _format_arms(report: dict) -> str:
    lines = ["arms " + " | ".join(report["arms"])]
    lines.append("mean seconds " + " | ".join(str(value) for value in report["mean_seconds"]))
    lines.append("mean tokens " + " | ".join(str(value) for value in report["mean_tokens"]))
    lines.append("mean detail " + " | ".join(str(value) for value in report["mean_detail"]))
    for row in report["rows"]:
        cells = " | ".join(_cell(cell) for cell in row["cells"])
        lines.append(f"{row['id']} repeat {row['repeat']} | {cells}")
    for prompt_id in report["regressed"]:
        lines.append(f"  regressed {prompt_id}")
    return "\n".join(lines)
