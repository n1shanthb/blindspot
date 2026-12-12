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
from pipeline_v2 import STAGE_CD_SCHEMA, derive_status_deterministic, stage_b_verify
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

    # Stage B: Deterministically verify citations & verbatim spans against ingested docs
    doc_map = {}
    for d in ingested["documents"]:
        import re
        norm = re.sub(r"\s+", " ", f"=== DOCUMENT {d['id']} | TITLE: {d['title']} | YEARS: {','.join(d.get('years', []))} ===\n{d['text']}")
        doc_map[d["id"]] = {"raw": d["text"], "norm": norm, "norm_lower": norm.lower(), "meta": d}

    stage_a_certs = []
    if res.get("output"):
        try:
            stage_a_certs = json.loads(res["output"]).get("certificates", [])
        except Exception:
            stage_a_certs = []

    stage_b_certs, cited_ids = stage_b_verify(stage_a_certs, doc_map)

    # Stage C/D: Adversarial Review & Deterministic Adjudication
    cd_res = {"status": "skipped", "usage": None, "elapsed_s": 0}
    final_certs = stage_b_certs
    if stage_b_certs and cited_ids:
        parts = [doc_map[did]["raw"] for did in sorted(cited_ids)]
        compact_ab = [
            {
                "case_id": c["case_id"],
                "claim_under_investigation": c.get("claim_under_investigation", ""),
                "stage_a_status": c.get("final_epistemic_status", ""),
                "supporting_evidence": c.get("supporting_evidence", []),
                "contradictory_evidence": c.get("contradictory_evidence", []),
                "missing_evidence": c.get("missing_evidence", []),
                "verified_quotes": c.get("verified_exact_quotes", []),
            }
            for c in stage_b_certs
        ]
        cd_prompt = (
            "You are Stage C (Adversarial Evidence Reviewer) & Stage D (Adjudicator) in Blindspot.\n"
            f"Output EXACTLY {len(compact_ab)} adjudicated certificates challenging documented-vs-operated controls, "
            "potential-vs-actual impact, defect-vs-causation, and verbatim quotation accuracy.\n\n"
            f"--- STAGE A+B ---\n{json.dumps(compact_ab, indent=1)}\n\n"
            f"--- VERIFIED ORIGINAL DOCS ---\n" + "\n\n".join(parts)
        )
        cd_res = transport.invoke(f"{label}_stageCD", cd_prompt, STAGE_CD_SCHEMA, api_key, limit=32000, hard=480)
        if cd_res.get("output"):
            raw_cd = json.loads(cd_res["output"])["certificates"]
            final_certs, _ = stage_b_verify(raw_cd, doc_map)
            for fc in final_certs:
                fc["derived_status"] = derive_status_deterministic(fc["dimensions"])

    return {
        "mode": "live",
        "label": label,
        "status": res.get("status"),
        "usage": res.get("usage"),
        "elapsed_s": res.get("elapsed_s"),
        "stage_cd_status": cd_res.get("status"),
        "stage_cd_usage": cd_res.get("usage"),
        "stage_cd_elapsed_s": cd_res.get("elapsed_s"),
        "ingest_summary": {
            "accepted_count": ingested["accepted_count"],
            "duplicate_count": ingested["duplicate_count"],
            "total_o200k_tokens": ingested["total_o200k_tokens"],
            "documents": included_meta,
        },
        "stage_a_certificates": stage_b_certs,
        "certificates": final_certs,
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

    # Load Stage C/D adversarial review results if available
    adv_by_case = {}
    adv_usage = None
    adv_elapsed = None
    adv_path = RUNS / "ablation_C_fullctx_plus_compact_CD.json"
    if adv_path.exists():
        adv_raw = json.loads(adv_path.read_text(encoding="utf-8"))
        adv_usage = adv_raw.get("usage")
        adv_elapsed = adv_raw.get("elapsed_s")
        for ac in adv_raw.get("adjudicated_certificates", []):
            adv_by_case[ac["case_id"]] = ac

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
            "stage_cd_review": adv_by_case.get(cid),
        })

    heldout = json.loads((RUNS / "heldout_results.json").read_text(encoding="utf-8")) if (RUNS / "heldout_results.json").exists() else None
    scaling = json.loads((RUNS / "scaling_results.json").read_text(encoding="utf-8")) if (RUNS / "scaling_results.json").exists() else None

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
            "documents_all": manifest["documents"],
            "documents_sample": manifest["documents"][:120],
        },
        "run_usage": arm_a_raw.get("usage"),
        "elapsed_s": arm_a_raw.get("elapsed_s"),
        "stage_cd_usage": adv_usage,
        "stage_cd_elapsed_s": adv_elapsed,
        "model": arm_a_raw.get("model"),
        "certificates": merged_certs,
        "c1_flagship_audit": c1_audit,
        "v1_benchmark": v1_comp["summary"],
        "v2_benchmark": [{k: v for k, v in r.items() if k != "per_case"} for r in v2_rescore],
        "v2_per_case_matrix": [
            {
                "arm": r["arm"],
                "cases": {
                    p["case_id"]: {
                        "expected": p["expected_v2_status"],
                        "predicted": p["predicted_status"],
                        "ok": p["derived_status_ok"],
                        "overclaim": p["causation_overclaim"],
                    }
                    for p in r["per_case"]
                },
            }
            for r in v2_rescore
        ],
        "heldout_results": heldout,
        "scaling_results": scaling,
    }
