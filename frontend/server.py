"""Small demo frontend. It shows each tool's output for the user's request.

Bind to localhost only. Start it with scripts/run_frontend.sh.
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from frustration_agent.loop import critic, execute_calls, propose_calls  # noqa: E402
from frustration_agent.paths import REPLAY, UBIQUITIN  # noqa: E402
from frustration_agent.tools import reference_wildtype, score_structure  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
HOST = "127.0.0.1"
PORT = 8766


def preview(result: dict) -> dict:
    """Keep the counts and a short sample so a large structure fits on the page."""
    if not isinstance(result, dict):
        return result
    shown = dict(result)
    residues = shown.get("residues")
    if isinstance(residues, list) and len(residues) > 40:
        shown["residue_count"] = len(residues)
        shown["residues"] = residues[:40]
        shown["preview"] = True
    groups = shown.get("groups")
    if isinstance(groups, dict):
        trimmed = {}
        for label, rows in groups.items():
            if isinstance(rows, list) and len(rows) > 20:
                trimmed[label] = rows[:20]
                shown["preview"] = True
            else:
                trimmed[label] = rows
        shown["groups"] = trimmed
    return shown


def ubiquitin_check() -> dict:
    reference = reference_wildtype()
    scored = score_structure(path=str(UBIQUITIN))
    if not scored.get("ok"):
        return scored
    errors = []
    for residue in scored["residues"]:
        expected = reference.get(residue["position"])
        if expected is None:
            errors.append(abs(residue["frustrampnn"]))
        else:
            errors.append(abs(residue["frustrampnn"] - expected))
    mae = sum(errors) / len(errors) if errors else None
    return {
        "ok": scored.get("ok"),
        "residues": len(scored["residues"]),
        "reference_residues": len(reference),
        "mae": mae,
        "match": mae == 0 and len(scored["residues"]) == len(reference) == 76,
        "first": scored["residues"][0] if scored["residues"] else None,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        self._send(status, json.dumps(payload, indent=2).encode(), "application/json")

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode() or "{}")

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in {"/", "/index.html"}:
            page = (STATIC / "index.html").read_bytes()
            self._send(200, page, "text/html; charset=utf-8")
            return
        if path == "/api/replay":
            self._send(200, REPLAY.read_bytes(), "application/json")
            return
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            payload = self._read_json()
        except json.JSONDecodeError:
            self._json(400, {"error": "request body is not JSON"})
            return
        if path == "/api/call":
            calls = [{"tool": payload.get("tool"), "arguments": payload.get("arguments") or {}}]
            results = execute_calls(calls)
            shown = []
            for item in results:
                copied = dict(item)
                if isinstance(copied.get("result"), dict):
                    copied["result"] = preview(copied["result"])
                shown.append(copied)
            self._json(200, {"results": shown})
            return
        if path == "/api/ask":
            question = str(payload.get("question", "")).strip()
            if not question:
                self._json(400, {"error": "question is empty"})
                return
            proposal = propose_calls(question)
            results = []
            if proposal.get("action") == "tools":
                results = execute_calls(proposal.get("calls") or [])
                for item in results:
                    if isinstance(item.get("result"), dict):
                        item["result"] = preview(item["result"])
            self._json(200, {"proposal": proposal, "results": results})
            return
        if path == "/api/critic":
            review = critic(payload.get("answer") or {}, payload.get("results") or [])
            self._json(200, review)
            return
        if path == "/api/demo/ubiquitin":
            self._json(200, ubiquitin_check())
            return
        self._json(404, {"error": "not found"})


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    sys.stderr.write(f"frontend at http://{HOST}:{PORT}\n")
    server.serve_forever()


if __name__ == "__main__":
    main()
