"""HTTP server for Blindspot Investigation Workspace (Recorded + Live modes)."""
from __future__ import annotations
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from blindspot.engine import (
    cancel_live_job,
    get_job_status,
    list_saved_investigations,
    load_recorded_investigation,
    load_saved_investigation,
    load_saved_investigation_doc,
    run_live_investigation,
    start_live_investigation_job,
)
from blindspot.verifier_v2 import load_corpus_records

UI_PATH = BASE / "blindspot" / "ui" / "index.html"
_CORPUS_CACHE = None


def get_corpus_cache() -> dict[str, dict]:
    global _CORPUS_CACHE
    if _CORPUS_CACHE is None:
        _CORPUS_CACHE = load_corpus_records()
    return _CORPUS_CACHE


def build_markdown_export(data: dict) -> str:
    title = data.get("title") or "Blindspot Evidence Integrity Report"
    lines = [
        f"# {title}",
        f"- Investigation ID: `{data.get('id', 'N/A')}`",
        f"- Mode: `{data.get('mode')}`",
        f"- Status: `{data.get('status', 'completed')}`",
        f"- Objective: {data.get('objective', '')}",
        f"- Model: `{data.get('model', 'subq-savant-1.4')}`",
        f"- Stage A Usage: `{json.dumps(data.get('run_usage') or data.get('usage'))}`",
        f"- Stage C/D Usage: `{json.dumps(data.get('stage_cd_usage'))}`",
        f"- Elapsed: `{data.get('elapsed_s')}s`",
        "",
        "## Executive Findings",
        data.get("executive_summary", ""),
        "",
        "## Evidence Certificates",
    ]
    for c in data.get("certificates", []):
        scd = c.get("stage_cd_review") or {}
        final_st = scd.get("derived_status") or c.get("final_epistemic_status")
        dims = scd.get("dimensions") or c.get("dimensions") or {}
        caus = dims.get("individual_causation_established") or dims.get("causal_attribution") or (
            "SUPPORTED" if c.get("individual_causation_proven") else "UNKNOWN"
        )
        lines.append(f"### {c.get('case_id')} — {final_st} (Stage A: {c.get('final_epistemic_status')})")
        if c.get("claim_type"):
            lines.append(f"- **Claim Type:** {c.get('claim_type')}")
        if c.get("applicable_requirement"):
            lines.append(f"- **Applicable Requirement:** {c.get('applicable_requirement')}")
        if c.get("compilation_coverage"):
            cov = c["compilation_coverage"]
            lines.append(f"- **Compiler Coverage:** `{cov.get('state')}` ({cov.get('verified_count')}/{cov.get('atom_count')} verified atoms)")
        lines.append(f"- **Claim:** {c.get('claim_under_investigation')}")
        lines.append(f"- **Scope:** {c.get('entity_and_software_version_scope')} ({c.get('relevant_time_interval')})")
        lines.append(f"- **Causal Attribution:** {caus}")
        if scd.get("status_change_reason"):
            lines.append(f"- **Adjudication Reason:** {scd.get('status_change_reason')}")
        lines.append(f"- **Supporting:** {'; '.join(scd.get('supporting_evidence') or c.get('supporting_evidence') or [])}")
        lines.append(f"- **Contradictory:** {'; '.join(scd.get('contradictory_evidence') or c.get('contradictory_evidence') or [])}")
        lines.append(f"- **Missing:** {'; '.join(scd.get('missing_evidence') or c.get('missing_evidence') or [])}")
        if scd.get("revised_or_rejected_notes"):
            lines.append(f"- **Adversarial Review:** {scd.get('revised_or_rejected_notes')}")
        lines.append("")
    return "\n".join(lines)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Never log query secrets or payloads; standard request line only
        super().log_message(format, *args)

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        ln = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(ln).decode("utf-8"))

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
        if parsed.path == "/api/investigations":
            return self._send(200, json.dumps({"investigations": list_saved_investigations()}).encode("utf-8"), "application/json")
        if parsed.path == "/api/investigation":
            qs = parse_qs(parsed.query)
            inv_id = (qs.get("id") or [""])[0].strip()
            data = load_saved_investigation(inv_id)
            if not data:
                return self._send(404, json.dumps({"error": "Investigation not found"}).encode(), "application/json")
            return self._send(200, json.dumps(data).encode("utf-8"), "application/json")
        if parsed.path == "/api/doc":
            qs = parse_qs(parsed.query)
            did = (qs.get("id") or [""])[0].strip()
            inv_id = (qs.get("inv_id") or [""])[0].strip()
            rec = load_saved_investigation_doc(inv_id, did) if (inv_id and inv_id != "horizon_recorded") else get_corpus_cache().get(did)
            if not rec:
                return self._send(
                    404,
                    json.dumps({"error": "Document not found (if using a fresh checkout without raw Horizon texts, see README.md to download the corpus)."}).encode(),
                    "application/json",
                )
            return self._send(200, json.dumps({"id": did, "meta": rec["meta"], "raw": rec["raw"], "norm": rec["norm"]}).encode("utf-8"), "application/json")
        if parsed.path == "/api/export":
            qs = parse_qs(parsed.query)
            inv_id = (qs.get("inv_id") or [""])[0].strip()
            data = load_saved_investigation(inv_id) if (inv_id and inv_id != "horizon_recorded") else load_recorded_investigation()
            if not data:
                return self._send(404, b"Investigation not found", "text/plain")
            md = build_markdown_export(data)
            return self._send(200, md.encode("utf-8"), "text/markdown; charset=utf-8")
        if parsed.path == "/api/investigate/status":
            qs = parse_qs(parsed.query)
            jid = (qs.get("job_id") or [""])[0].strip()
            st = get_job_status(jid)
            if not st:
                return self._send(404, json.dumps({"error": "Job not found"}).encode(), "application/json")
            return self._send(200, json.dumps(st).encode("utf-8"), "application/json")
        self._send(404, b"Not found", "text/plain")

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/api/investigate/live", "/api/investigate/start"):
            payload = self._read_json()
            api_key = (payload.get("api_key") or "").strip()
            objective = (payload.get("objective") or "").strip()
            title = (payload.get("title") or "Live Operational Investigation").strip()
            docs = payload.get("documents") or []
            if not api_key or not objective or not docs:
                return self._send(400, json.dumps({"error": "api_key, objective, and documents are required"}).encode(), "application/json")
            if parsed.path == "/api/investigate/start":
                job = start_live_investigation_job(docs, objective, api_key, title=title)
                return self._send(202, json.dumps(job).encode("utf-8"), "application/json")
            res = run_live_investigation(docs, objective, api_key, title=title)
            return self._send(200, json.dumps(res).encode("utf-8"), "application/json")
        if parsed.path == "/api/investigate/cancel":
            payload = self._read_json()
            jid = (payload.get("job_id") or "").strip()
            ok = cancel_live_job(jid)
            return self._send(200 if ok else 404, json.dumps({"cancelled": ok}).encode(), "application/json")
        self._send(404, b"Not found", "text/plain")


def main(port: int = 8765):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Blindspot workspace listening on http://127.0.0.1:{port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    main(port)
