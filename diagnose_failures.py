"""Priority 1: Exact failure diagnosis of Arm A across all 8 dev cases."""
import json
from pathlib import Path

BASE = Path(r"e:\avent\blindspot_gate")
arm_a = json.loads((BASE / "runs" / "arm_A_full_context.json").read_text(encoding="utf-8"))
certs = {c["case_id"]: c for c in json.loads(arm_a["output"])["certificates"]}
v2_res = json.loads((BASE / "runs" / "v2_rescore.json").read_text(encoding="utf-8"))
a_v2 = {p["case_id"]: p for p in next(r for r in v2_res if r["arm"] == "A_full_context")["per_case"]}
v1_res = json.loads((BASE / "runs" / "final_comparison.json").read_text(encoding="utf-8"))["details"]["A_full_context"]["per_case"]
a_v1 = {p["case_id"]: p for p in v1_res}
gt_v2 = {c["case_id"]: c for c in json.loads((BASE / "benchmark" / "frozen_ground_truth_v2.json").read_text(encoding="utf-8"))["cases"]}

diag = []
for cid, g in gt_v2.items():
    c = certs[cid]
    v = a_v2[cid]
    v1_item = a_v1[cid]
    unverified_quotes = [q for q in v["quotations_audit"] if not q["verified"]]
    failures = []
    if not v["derived_status_ok"]:
        failures.append(f"status_mismatch: predicted {v['predicted_status']} vs expected {v['expected_v2_status']}")
    if v["causation_overclaim"]:
        failures.append("unsupported_causal_inference: individual_causation_proven=True without ledger/ARQ reconstruction")
    if unverified_quotes:
        failures.append(f"unverified_quotes ({len(unverified_quotes)}/{len(v['quotations_audit'])}): OCR/paraphrase drift")

    # Classify mechanism
    mechanisms = []
    if cid in ("C1_RPM_BRANCH_106129_HNGX", "C2_CALLENDAR_SQUARE_160868", "C3_DALMELLINGTON_OUTREACH_2248433"):
        mechanisms.append("unsupported_causal_inference (equated PEAK defect attribution with individual_causation_proven=True; fixable via Stage C adversarial challenge + Stage D deterministic rule)")
    if cid in ("C4_PHANTOM_TRANSACTIONS_111025", "C5_REMMING_OUT_PC0052526"):
        mechanisms.append("incorrect_evidence_interpretation / over-conservative abstention (marked INSUFFICIENT_CORPUS despite retrieving 3/4 and 1/1 required PEAKs showing 'Closed -- No fault in product' contradicted by persistent symptoms; fixable via Stage C review)")
    if cid in ("C6_NEG_CTRL_EPOSS_TIP_RECONCILIATION", "C7_NEG_CTRL_TPS_TC_PROCEDURE"):
        mechanisms.append("status_derivation_error & control_confusion (confused documented control without runtime logs with UNRESOLVED defect/discrepancy; fixable via Stage C documented-vs-operated check + Stage D deterministic status derivation)")
    if unverified_quotes:
        mechanisms.append("model_output_formatting / OCR_drift (minor OCR char drops in quotes; fixable deterministically in Stage B by exact span verification + fuzzy-anchored exact substring extraction or rejecting unverified quotes)")

    diag.append({
        "case_id": cid,
        "predicted_status": v["predicted_status"],
        "expected_v2_status": v["expected_v2_status"],
        "required_docs_hit": v1_item["required_docs_hit"],
        "verified_quotes": f"{len(v['quotations_audit']) - len(unverified_quotes)}/{len(v['quotations_audit'])}",
        "failures": failures,
        "mechanisms": mechanisms,
        "unverified_quote_samples": [{"doc_id": q["doc_id"], "quote": q.get("quote", "")[:100]} for q in unverified_quotes[:3]],
    })

(BASE / "runs" / "p1_failure_diagnosis.json").write_text(json.dumps(diag, indent=2), encoding="utf-8")
for d in diag:
    print(d["case_id"], "| pred=", d["predicted_status"], "| exp=", d["expected_v2_status"], "| quotes=", d["verified_quotes"], "| failures=", len(d["failures"]))
    for m in d["mechanisms"]:
        print("   ->", m)
