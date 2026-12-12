"""HTTP server for Blindspot Investigation Workspace (Recorded + Live modes)."""
from __future__ import annotations
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(r"e:\avent\blindspot_gate")
sys.path.insert(0, str(BASE))

from blindspot.engine import load_recorded_investigation, run_live_investigation
from verifier_v2 import load_corpus_records

UI_PATH = BASE / "blindspot" / "ui" / "index.html"
_CORPUS_CACHE = None


def get_corpus_cache() -> dict[str, dict]:
    global _CORPUS_CACHE
    if _CORPUS_CACHE is None:
        _CORPUS_CACHE = load_corpus_records()
    return _CORPUS_CACHE


def build_markdown_export(data: dict) -> str:
    lines = [
        "# Blindspot Evidence Integrity Report",
        f"- Mode: `{data.get('mode')}`",
        f"- Model: `{data.get('model', 'subq-savant-1.4')}`",
        f"- Usage: `{json.dumps(data.get('run_usage') or data.get('usage'))}`",
        f"- Elapsed: `{data.get('elapsed_s')}s`",
        "",
        "## Evidence Certificates",
    ]
    for c in data.get("certificates", []):
        lines.append(f"### {c.get('case_id')} — {c.get('final_epistemic_status')}")
        lines.append(f"- **Claim:** {c.get('claim_under_investigation')}")
        lines.append(f"- **Scope:** {c.get('entity_and_software_version_scope')} ({c.get('relevant_time_interval')})")
        lines.append(f"- **Individual Causation Proven:** {c.get('individual_causation_proven')}")
        lines.append(f"- **Supporting:** {'; '.join(c.get('supporting_evidence', []))}")
        lines.append(f"- **Contradictory:** {'; '.join(c.get('contradictory_evidence', []))}")
        lines.append(f"- **Missing:** {'; '.join(c.get('missing_evidence', []))}")
        lines.append("")
    return "\n".join(lines)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        static_map = {
            "/": (UI_PATH, "text/html; charset=utf-8"),
            "/index.html": (UI_PATH, "text/html; charset=utf-8"),
            "/tokens.css": (UI_PATH.parent / "tokens.css", "text/css; charset=utf-8"),
            "/style.css": (UI_PATH.parent / "style.css", "text/css; charset=utf-8"),
            "/app.js": (UI_PATH.parent / "app.js", "application/javascript; charset=utf-8"),
            "/assets/contours.svg": (UI_PATH.parent / "assets" / "contours.svg", "image/svg+xml"),
            "/assets/grid.svg": (UI_PATH.parent / "assets" / "grid.svg", "image/svg+xml"),
            "/assets/logo.svg": (UI_PATH.parent / "assets" / "logo.svg", "image/svg+xml"),
        }
        if parsed.path in static_map:
            fpath, ctype = static_map[parsed.path]
            if fpath.is_file():
                return self._send(200, fpath.read_bytes(), ctype)
            return self._send(404, b"Not found", "text/plain")
        if parsed.path == "/api/health":
            return self._send(200, json.dumps({"ok": True}).encode(), "application/json")
        if parsed.path == "/api/recorded":
            data = load_recorded_investigation()
            return self._send(200, json.dumps(data).encode("utf-8"), "application/json")
        if parsed.path == "/api/doc":
            qs = parse_qs(parsed.query)
            did = (qs.get("id") or [""])[0].strip()
            rec = get_corpus_cache().get(did)
            if not rec:
                return self._send(404, json.dumps({"error": "Document not found"}).encode(), "application/json")
            return self._send(200, json.dumps({"id": did, "meta": rec["meta"], "raw": rec["raw"], "norm": rec["norm"]}).encode("utf-8"), "application/json")
        if parsed.path == "/api/export":
            data = load_recorded_investigation()
            md = build_markdown_export(data)
            return self._send(200, md.encode("utf-8"), "text/markdown; charset=utf-8")
        self._send(404, b"Not found", "text/plain")

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/investigate/live":
            ln = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(ln).decode("utf-8"))
            api_key = (payload.get("api_key") or "").strip()
            objective = (payload.get("objective") or "").strip()
            docs = payload.get("documents") or []
            if not api_key or not objective or not docs:
                return self._send(400, json.dumps({"error": "api_key, objective, and documents are required"}).encode(), "application/json")
            res = run_live_investigation(docs, objective, api_key)
            return self._send(200, json.dumps(res).encode("utf-8"), "application/json")
        self._send(404, b"Not found", "text/plain")


def main(port: int = 8765):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Blindspot workspace listening on http://127.0.0.1:{port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    main(port)
