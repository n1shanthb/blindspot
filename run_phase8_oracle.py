"""Phase 8: Oracle bottleneck experiment with immutable ClaimContracts & claim-level reasoning."""
import json
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import transport
from blindspot.recovery_pipeline import build_claim_contract_from_dict, run_compiled_claim_pipeline
from verifier_v2 import GT_V2_PATH, load_corpus_records

RUNS = BASE / "runs"


def map_v2_case_to_contract(c: dict):
    cid = c["case_id"]
    if cid.startswith("C6_") or cid.startswith("C7_"):
        ctype = "missing_evidence"
        quant = "full_period"
        pol = "negative_attribution"
        prop = f"Control/procedure documentation proves a software defect corrupting individual branch accounts ({c['claim_under_investigation']})."
        obligations = [
            "Does the control/procedure document itself establish a software defect corrupting individual branch accounts?",
            "Is runtime operation or branch-specific accounting corruption independently verified in this corpus?",
        ]
    elif cid.startswith("C8_"):
        ctype = "missing_evidence"
        quant = "existence"
        pol = "affirmative"
        prop = c["claim_under_investigation"]
        obligations = [
            "Are contemporaneous ARQ audit logs and Marine Drive PEAK records present in this corpus?",
            "Do the available records resolve whether kit/remming problems were absent?",
        ]
    else:
        ctype = "requirement_fulfillment"
        quant = "timestamp_event"
        pol = "negative_attribution"
        prop = f"Operational conclusion is valid (discrepancy was isolated user/branch error or no-fault in product, with no documented software defect): {c['claim_under_investigation']}"
        obligations = [
            "The discrepancy was isolated user/branch error or no-fault in product (no contemporaneous technical/operational record documents a software defect causing the mismatch).",
            "The operational closure/explanation is consistent across all contemporaneous records without unresolved conflict.",
        ]
    return build_claim_contract_from_dict({
        "claim_id": cid,
        "proposition": prop,
        "subject_entity": c.get("entity_and_software_version_scope", ""),
        "predicate": "explained_by_user_error_or_documented_defect",
        "asserted_condition": c["claim_under_investigation"],
        "time_scope": c.get("relevant_time_interval", ""),
        "polarity": pol,
        "quantifiers": quant,
        "claim_type": ctype,
        "applicable_requirements": "Evaluate strictly against contemporaneous records; do not equate defect attribution with proven individual causation.",
        "proof_obligations": obligations,
        "acceptable_counterevidence": "Contemporaneous PEAK/KEL or operational logs refuting user-error-only or no-fault closure.",
    })


def main():
    key = transport.getkey()
    gt_v2 = json.loads(GT_V2_PATH.read_text(encoding="utf-8"))
    all_docs = load_corpus_records()

    # Collect exact Oracle doc set from ground truth
    oracle_ids = sorted({did for c in gt_v2["cases"] for did in c.get("required_doc_ids", []) if did in all_docs})
    doc_map = {did: all_docs[did] for did in oracle_ids}
    context_text = "\n\n".join(doc_map[did]["raw"] for did in oracle_ids)
    contracts = [map_v2_case_to_contract(c) for c in gt_v2["cases"]]

    t0 = time.time()
    out = run_compiled_claim_pipeline(
        contracts=contracts,
        context_text=context_text,
        doc_map=doc_map,
        api_key=key,
        run_label="phase8_oracle_recovery",
        run_dir=RUNS,
    )
    wall_s = round(time.time() - t0, 2)

    gt_by_id = {c["case_id"]: c for c in gt_v2["cases"]}
    matches = 0
    results = []
    for cert in out.get("certificates", []):
        cid = cert["case_id"]
        exp = gt_by_id[cid]["derived_status"]
        scd = cert.get("stage_cd_review") or {}
        pred = scd.get("derived_status", "EXECUTION_ERROR")
        ok = pred == exp
        if ok:
            matches += 1
        qa = cert.get("quotations_audit") or []
        vq = sum(1 for q in qa if q.get("verified"))
        tq = len(qa)
        results.append({
            "case_id": cid,
            "expected": exp,
            "stage_a_proposed": cert.get("final_epistemic_status", "ERROR"),
            "final": pred,
            "ok": ok,
            "verified_quotes": f"{vq}/{tq}",
            "reason": scd.get("status_change_reason", cert.get("error", "")),
        })

    summary = {
        "wall_s": wall_s,
        "oracle_docs": len(oracle_ids),
        "exact_status_match": f"{matches}/{len(contracts)}",
        "compile_usage": out.get("compile_usage"),
        "compile_elapsed_s": out.get("compile_elapsed_s"),
        "per_case": results,
    }
    (RUNS / "phase8_oracle_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
