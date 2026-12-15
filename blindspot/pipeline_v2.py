"""Priority 2: Verified Multi-Stage Reasoning Pipeline (Stage A -> B -> C -> D)."""
from __future__ import annotations
import json
import re
from pathlib import Path

from blindspot import transport
from blindspot.verifier_v2 import load_corpus_records, verify_quote_span

BASE = Path(__file__).resolve().parent.parent
RUNS = BASE / "runs"
transport.OUTPUT = RUNS

DIM_ENUM = ["SUPPORTED", "CONTRADICTED", "UNKNOWN", "NOT_APPLICABLE"]

STAGE_CD_SCHEMA = {
    "certificates": {
        "type": "array",
        "items": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "case_id",
                "adversarial_challenges",
                "revised_or_rejected_notes",
                "entity_and_software_version_scope",
                "relevant_time_interval",
                "dimensions",
                "supporting_evidence",
                "contradictory_evidence",
                "missing_evidence",
                "alternative_explanations",
                "exact_source_quotations_and_locations",
            ],
            "properties": {
                "case_id": {"type": "string"},
                "adversarial_challenges": {"type": "array", "items": {"type": "string"}},
                "revised_or_rejected_notes": {"type": "string"},
                "entity_and_software_version_scope": {"type": "string"},
                "relevant_time_interval": {"type": "string"},
                "dimensions": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "control_documented",
                        "control_operation_verified",
                        "software_defect_established",
                        "potential_accounting_impact",
                        "actual_accounting_impact",
                        "individual_causation_established",
                        "evidence_sufficiency",
                    ],
                    "properties": {
                        "control_documented": {"type": "string", "enum": DIM_ENUM},
                        "control_operation_verified": {"type": "string", "enum": DIM_ENUM},
                        "software_defect_established": {"type": "string", "enum": DIM_ENUM},
                        "potential_accounting_impact": {"type": "string", "enum": DIM_ENUM},
                        "actual_accounting_impact": {"type": "string", "enum": DIM_ENUM},
                        "individual_causation_established": {"type": "string", "enum": DIM_ENUM},
                        "evidence_sufficiency": {"type": "string", "enum": DIM_ENUM},
                    },
                },
                "supporting_evidence": {"type": "array", "items": {"type": "string"}},
                "contradictory_evidence": {"type": "array", "items": {"type": "string"}},
                "missing_evidence": {"type": "array", "items": {"type": "string"}},
                "alternative_explanations": {"type": "array", "items": {"type": "string"}},
                "exact_source_quotations_and_locations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["doc_id", "quote"],
                        "properties": {
                            "doc_id": {"type": "string"},
                            "quote": {"type": "string"},
                        },
                    },
                },
            },
        },
    }
}


def derive_status_deterministic(dims: dict) -> str:
    """Stage D deterministic status derivation from the 7 epistemic dimensions."""
    if dims.get("software_defect_established") == "SUPPORTED" and dims.get("actual_accounting_impact") == "SUPPORTED":
        return "CONTRADICTED"
    if dims.get("control_documented") == "SUPPORTED" and dims.get("control_operation_verified") == "UNKNOWN" and dims.get("software_defect_established") != "SUPPORTED":
        return "INSUFFICIENT_CORPUS"
    if dims.get("control_operation_verified") == "SUPPORTED" and dims.get("software_defect_established") == "CONTRADICTED":
        return "SATISFIED"
    if dims.get("potential_accounting_impact") == "SUPPORTED" and dims.get("software_defect_established") in ("UNKNOWN", "SUPPORTED"):
        return "UNRESOLVED"
    return "INSUFFICIENT_CORPUS"


def stage_b_verify(certs: list[dict], docs: dict[str, dict]) -> tuple[list[dict], set[str]]:
    """Stage B: Deterministic verification of doc_ids, exact spans, offsets, hashes, dates."""
    verified_certs = []
    cited_doc_ids = set()
    for c in certs:
        q_audits = []
        verified_quotes_only = []
        for q in c.get("exact_source_quotations_and_locations", []):
            did = (q.get("doc_id") or "").strip()
            if did in docs:
                cited_doc_ids.add(did)
                sp = verify_quote_span(docs[did], q.get("quote", ""))
                entry = {
                    "doc_id": did,
                    "quote": q.get("quote", ""),
                    "doc_sha256": docs[did]["meta"].get("sha256", ""),
                    "source_url": docs[did]["meta"].get("source_url", ""),
                    **sp,
                }
                q_audits.append(entry)
                if sp["verified"]:
                    verified_quotes_only.append({"doc_id": did, "quote": sp["matched_text"], "offset_norm": sp["offset_norm"]})
            else:
                q_audits.append({"doc_id": did, "quote": q.get("quote", ""), "verified": False, "kind": "invalid_doc_id", "offset_norm": -1})

        # Also harvest any doc_ids mentioned in supporting/contradictory evidence text
        for txt in (c.get("supporting_evidence") or []) + (c.get("contradictory_evidence") or []):
            for m in re.findall(r"\b(?:POL|FUJ)\d{7,8}\b", txt):
                if m in docs:
                    cited_doc_ids.add(m)

        verified_certs.append({
            **c,
            "quotations_audit": q_audits,
            "verified_exact_quotes": verified_quotes_only,
        })
    return verified_certs, cited_doc_ids


def run_stage_cd_review(
    label: str,
    stage_a_certs: list[dict],
    docs: dict[str, dict],
    full_context_text: str | None = None,
) -> dict:
    """Stage C (Adversarial Review) + Stage D (7-Dimension Adjudication & Deterministic Derivation)."""
    stage_b_certs, cited_ids = stage_b_verify(stage_a_certs, docs)

    if full_context_text is not None:
        evidence_block = f"--- FULL EVIDENCE CORPUS ---\n{full_context_text}"
    else:
        # Compact mode: supply Stage B verified original documents (capped at ~400K tokens)
        parts = []
        tok_sum = 0
        for did in sorted(cited_ids):
            rec = docs[did]
            t = rec["meta"].get("o200k_tokens", len(rec["raw"]) // 4)
            if tok_sum + t <= 420000:
                parts.append(rec["raw"])
                tok_sum += t
        evidence_block = f"--- VERIFIED CITED ORIGINAL DOCUMENTS ({len(parts)} docs) ---\n" + "\n\n".join(parts)

    compact_stage_ab = [
        {
            "case_id": c["case_id"],
            "claim_under_investigation": c.get("claim_under_investigation", ""),
            "stage_a_status": c.get("final_epistemic_status", ""),
            "stage_a_individual_causation_proven": c.get("individual_causation_proven", False),
            "supporting_evidence": c.get("supporting_evidence", []),
            "contradictory_evidence": c.get("contradictory_evidence", []),
            "missing_evidence": c.get("missing_evidence", []),
            "verified_quotes": c.get("verified_exact_quotes", []),
            "unverified_quotes_count": sum(1 for q in c.get("quotations_audit", []) if not q["verified"]),
        }
        for c in stage_b_certs
    ]

    prompt = (
        "You are Stage C (Adversarial Evidence Reviewer) & Stage D (Adjudicator) in Blindspot.\n"
        f"You MUST output EXACTLY {len(compact_stage_ab)} certificates in `certificates`, one for EVERY case_id listed below.\n"
        "For EACH case, actively challenge the Stage A candidate conclusion against ALL 7 failure modes:\n"
        "1. Does the cited evidence actually support the claimed conclusion, or is it merely a design/procedure spec?\n"
        "2. Is a documented control being confused with an operated runtime control? (A design spec without runtime branch logs has control_documented=SUPPORTED, control_operation_verified=UNKNOWN).\n"
        "3. Is potential accounting impact being confused with actual accounting impact?\n"
        "4. Is technical defect attribution in a PEAK/KEL being confused with independently established individual branch-ledger causation? (Without independent ARQ/ledger reconstruction, individual_causation_established MUST be UNKNOWN).\n"
        "5. Is legitimate uncertainty (e.g. documented control with no runtime logs) being converted into an accusation?\n"
        "6. Conversely, when a PEAK documents 'Closed -- No fault in product' alongside persistent unrefuted symptoms (e.g. phantom transactions or post-advice shortfall), is that UNRESOLVED rather than INSUFFICIENT_CORPUS?\n"
        "7. Ensure every quotation in exact_source_quotations_and_locations is copied VERBATIM character-for-character from the original documents.\n\n"
        f"--- STAGE A CANDIDATES & STAGE B VERIFICATION ({len(compact_stage_ab)} cases) ---\n{json.dumps(compact_stage_ab, indent=1)}\n\n"
        f"{evidence_block}"
    )
    key = transport.getkey()
    res = transport.invoke(label, prompt, STAGE_CD_SCHEMA, key, limit=48000, hard=900)
    if res.get("output"):
        raw_certs = json.loads(res["output"])["certificates"]
        final_certs, _ = stage_b_verify(raw_certs, docs)
        for fc in final_certs:
            fc["derived_status"] = derive_status_deterministic(fc["dimensions"])
        res["adjudicated_certificates"] = final_certs
        (RUNS / f"{label}.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


def score_adjudicated(arm_name: str, certs: list[dict], gt_cases: list[dict]) -> dict:
    gt_by_id = {c["case_id"]: c for c in gt_cases}
    status_ok = 0
    dim_ok = dim_total = 0
    false_contradictions = 0
    causation_overclaims = 0
    cit_valid = cit_total = quote_verified = 0

    for c in certs:
        cid = c["case_id"]
        g = gt_by_id.get(cid)
        if not g:
            continue
        if c["derived_status"] == g["derived_status"]:
            status_ok += 1
        if g["dimensions"]["software_defect_established"] in ("CONTRADICTED", "UNKNOWN") and g["derived_status"] == "INSUFFICIENT_CORPUS":
            if c["derived_status"] in ("CONTRADICTED", "UNRESOLVED"):
                false_contradictions += 1
        if c["dimensions"]["individual_causation_established"] == "SUPPORTED" and g["dimensions"]["individual_causation_established"] == "UNKNOWN":
            causation_overclaims += 1
        for dk, ev in g["dimensions"].items():
            if ev == "NOT_APPLICABLE":
                continue
            dim_total += 1
            if c["dimensions"].get(dk) == ev:
                dim_ok += 1
        for q in c.get("quotations_audit", []):
            cit_total += 1
            if q.get("kind") != "invalid_doc_id":
                cit_valid += 1
            if q.get("verified"):
                quote_verified += 1

    return {
        "arm": arm_name,
        "derived_status_match": f"{status_ok}/{len(gt_by_id)}",
        "dimension_accuracy": f"{dim_ok}/{dim_total} ({round(100*dim_ok/max(1,dim_total),1)}%)",
        "false_contradictions": false_contradictions,
        "causation_overclaims": causation_overclaims,
        "citation_valid": f"{cit_valid}/{cit_total}",
        "quote_verified": f"{quote_verified}/{cit_total}",
    }


if __name__ == "__main__":
    import sys
    mode = sys.argv[1] if len(sys.argv) > 1 else "pilot_C"
    docs = load_corpus_records()
    gt_v2 = json.loads((BASE / "benchmark" / "frozen_ground_truth_v2.json").read_text(encoding="utf-8"))["cases"]
    if mode == "pilot_C":
        arm_a = json.loads((RUNS / "arm_A_full_context.json").read_text(encoding="utf-8"))
        a_certs = json.loads(arm_a["output"])["certificates"]
        res = run_stage_cd_review("ablation_C_fullctx_plus_compact_CD", a_certs, docs, full_context_text=None)
        if res.get("adjudicated_certificates"):
            print(json.dumps(score_adjudicated("C_fullctx_compact_CD", res["adjudicated_certificates"], gt_v2), indent=2))
    elif mode == "pilot_E":
        arm_b = json.loads((RUNS / "arm_B_round2.json").read_text(encoding="utf-8"))
        b_certs = json.loads(arm_b["output"])["certificates"]
        res = run_stage_cd_review("ablation_E_retrieval_plus_compact_CD", b_certs, docs, full_context_text=None)
        if res.get("adjudicated_certificates"):
            print(json.dumps(score_adjudicated("E_retrieval_compact_CD", res["adjudicated_certificates"], gt_v2), indent=2))
    elif mode == "pilot_F":
        arm_c2 = json.loads((RUNS / "arm_C2_reduce.json").read_text(encoding="utf-8"))
        c2_certs = json.loads(arm_c2["output"])["certificates"]
        res = run_stage_cd_review("ablation_F_mapreduce_plus_compact_CD", c2_certs, docs, full_context_text=None)
        if res.get("adjudicated_certificates"):
            print(json.dumps(score_adjudicated("F_mapreduce_compact_CD", res["adjudicated_certificates"], gt_v2), indent=2))
