"""Blindspot investigation engine: Live Savant streaming + Recorded Horizon mode."""
from __future__ import annotations
import json
import sys
import time
from pathlib import Path

BASE = Path(r"e:\avent\blindspot_gate")
sys.path.insert(0, str(BASE))

import transport
from blindspot.ingest import assemble_global_context, ingest_documents
from verifier import OUTPUT_PROPS
from verifier_v2 import GT_V2_PATH, load_corpus_records, verify_quote_span

RUNS = BASE / "runs"
BENCH = BASE / "benchmark"


def run_live_investigation(raw_docs: list[dict], objective: str, api_key: str) -> dict:
    """Run a real live investigation against Savant with user-provided API key."""
    ingested = ingest_documents(raw_docs)
    context_text, included_meta = assemble_global_context(ingested["documents"])
    prompt = (
        "You are Blindspot, an evidence integrity engine auditing operational records.\n"
        "Reconstruct whether reported claims/discrepancies are supported, contradicted, unresolved, "
        "or lack sufficient corpus evidence. Separate documented controls, runtime operation, "
        "software defect existence, potential impact, actual impact, and individual causation.\n"
        "Only cite exact document IDs and verbatim quotations from the supplied corpus.\n\n"
        f"INVESTIGATIVE OBJECTIVE:\n{objective}\n\n"
        f"--- OPERATIONAL EVIDENCE CORPUS ({len(included_meta)} documents, {ingested['total_o200k_tokens']} o200k tokens) ---\n"
        f"{context_text}"
    )
    label = f"live_{int(time.time())}"
    transport.OUTPUT = RUNS
    res = transport.invoke(label, prompt, OUTPUT_PROPS, api_key, limit=48000, hard=660)

    # Deterministically verify citations & verbatim spans against ingested docs
    doc_map = {}
    for d in ingested["documents"]:
        import re
        norm = re.sub(r"\s+", " ", f"=== DOCUMENT {d['id']} | TITLE: {d['title']} | YEARS: {','.join(d.get('years', []))} ===\n{d['text']}")
        doc_map[d["id"]] = {"norm": norm, "norm_lower": norm.lower(), "meta": d}

    certs = []
    if res.get("output"):
        try:
            certs = json.loads(res["output"]).get("certificates", [])
        except Exception:
            certs = []

    verified_certs = []
    for c in certs:
        q_audits = []
        for q in c.get("exact_source_quotations_and_locations", []):
            did = (q.get("doc_id") or "").strip()
            if did in doc_map:
                sp = verify_quote_span(doc_map[did], q.get("quote", ""))
                q_audits.append({"doc_id": did, "doc_sha256": doc_map[did]["meta"]["sha256"], "source_url": doc_map[did]["meta"]["source_url"], **sp})
            else:
                q_audits.append({"doc_id": did, "verified": False, "kind": "invalid_doc_id", "offset_norm": -1})
        verified_certs.append({**c, "quotations_audit": q_audits})

    return {
        "mode": "live",
        "label": label,
        "status": res.get("status"),
        "usage": res.get("usage"),
        "elapsed_s": res.get("elapsed_s"),
        "ingest_summary": {
            "accepted_count": ingested["accepted_count"],
            "duplicate_count": ingested["duplicate_count"],
            "total_o200k_tokens": ingested["total_o200k_tokens"],
            "documents": included_meta,
        },
        "certificates": verified_certs,
    }


def load_recorded_investigation() -> dict:
    """Load the actual saved Horizon experimental results (no fabrication)."""
    manifest = json.loads((BENCH / "corpus_manifest.json").read_text(encoding="utf-8"))
    gt_v2 = json.loads(GT_V2_PATH.read_text(encoding="utf-8"))
    arm_a_raw = json.loads((RUNS / "arm_A_full_context.json").read_text(encoding="utf-8"))
    arm_a_certs = json.loads(arm_a_raw["output"])["certificates"]
    v2_rescore = json.loads((RUNS / "v2_rescore.json").read_text(encoding="utf-8"))
    c1_audit = json.loads((RUNS / "c1_c6_c7_audit.json").read_text(encoding="utf-8"))
    v1_comp = json.loads((RUNS / "final_comparison.json").read_text(encoding="utf-8"))

    a_v2 = next(r for r in v2_rescore if r["arm"] == "A_full_context")
    audit_by_case = {p["case_id"]: p for p in a_v2["per_case"]}
    gt_by_case = {c["case_id"]: c for c in gt_v2["cases"]}

    merged_certs = []
    for c in arm_a_certs:
        cid = c["case_id"]
        merged_certs.append({
            **c,
            "v2_ground_truth": gt_by_case.get(cid, {}),
            "v2_audit": audit_by_case.get(cid, {}),
        })

    return {
        "mode": "recorded",
        "corpus_summary": {
            "total_kept_pool": manifest["total_kept_pool"],
            "total_kept_pool_tokens": manifest["total_kept_pool_tokens"],
            "rejected_stats": manifest["rejected_stats"],
            "frozen_doc_count": manifest["frozen_doc_count"],
            "frozen_fuj_count": manifest["frozen_fuj_count"],
            "frozen_pol_count": manifest["frozen_pol_count"],
            "frozen_o200k_tokens": manifest["frozen_o200k_tokens"],
            "documents_sample": manifest["documents"][:120],
        },
        "run_usage": arm_a_raw.get("usage"),
        "elapsed_s": arm_a_raw.get("elapsed_s"),
        "model": arm_a_raw.get("model"),
        "certificates": merged_certs,
        "c1_flagship_audit": c1_audit,
        "v1_benchmark": v1_comp["summary"],
        "v2_benchmark": [{k: v for k, v in r.items() if k != "per_case"} for r in v2_rescore],
    }
