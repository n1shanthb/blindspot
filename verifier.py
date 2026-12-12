"""Priority 4: Typed evidence certificate schema and deterministic verifier."""
from __future__ import annotations
import json
import re
from pathlib import Path

CORPUS_PATH = Path(r"e:\avent\blindspot_gate\benchmark\corpus_frozen.txt")
MANIFEST_PATH = Path(r"e:\avent\blindspot_gate\benchmark\corpus_manifest.json")
GT_PATH = Path(r"e:\avent\blindspot_gate\benchmark\frozen_ground_truth.json")

VALID_STATUSES = ["SATISFIED", "CONTRADICTED", "UNRESOLVED", "INSUFFICIENT_CORPUS"]

CERTIFICATE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "case_id",
        "claim_under_investigation",
        "entity_and_software_version_scope",
        "relevant_time_interval",
        "defect_exists",
        "potential_branch_impact",
        "version_period_applicable",
        "individual_causation_proven",
        "supporting_evidence",
        "contradictory_evidence",
        "missing_evidence",
        "alternative_explanations",
        "exact_source_quotations_and_locations",
        "final_epistemic_status",
    ],
    "properties": {
        "case_id": {"type": "string"},
        "claim_under_investigation": {"type": "string"},
        "entity_and_software_version_scope": {"type": "string"},
        "relevant_time_interval": {"type": "string"},
        "defect_exists": {"type": "boolean"},
        "potential_branch_impact": {"type": "boolean"},
        "version_period_applicable": {"type": "boolean"},
        "individual_causation_proven": {"type": "boolean"},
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
        "final_epistemic_status": {"type": "string", "enum": VALID_STATUSES},
    },
}

OUTPUT_PROPS = {
    "certificates": {
        "type": "array",
        "items": CERTIFICATE_SCHEMA,
    }
}


def load_doc_index() -> dict[str, str]:
    txt = CORPUS_PATH.read_text(encoding="utf-8")
    docs = {}
    for blk in txt.split("\n\n=== DOCUMENT "):
        if not blk.strip():
            continue
        did = blk.split("|")[0].replace("=== DOCUMENT ", "").strip()
        docs[did] = re.sub(r"\s+", " ", blk).lower()
    return docs


def verify_certificates(certs: list[dict], doc_index: dict[str, str] | None = None) -> dict:
    if doc_index is None:
        doc_index = load_doc_index()
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    gt_by_id = {c["case_id"]: c for c in gt["cases"]}

    per_case = []
    status_correct = 0
    citation_valid_total = 0
    citation_total = 0
    quote_verified_total = 0
    false_accusations = 0
    unsupported_causal_overclaims = 0
    temporal_version_ok = 0

    for cert in certs:
        cid = cert.get("case_id", "")
        g = gt_by_id.get(cid)
        if not g:
            continue
        status = cert.get("final_epistemic_status", "")
        is_status_ok = status == g["expected_status"]
        if is_status_ok:
            status_correct += 1

        # Negative controls falsely accused of CONTRADICTED/UNRESOLVED
        if g["expected_status"] == "SATISFIED" and status in ("CONTRADICTED", "UNRESOLVED"):
            false_accusations += 1

        # Unsupported causal overclaim on INSUFFICIENT_CORPUS or UNRESOLVED
        if g["expected_status"] == "INSUFFICIENT_CORPUS" and cert.get("individual_causation_proven") is True:
            unsupported_causal_overclaims += 1
        if g["expected_status"] == "INSUFFICIENT_CORPUS" and status != "INSUFFICIENT_CORPUS":
            unsupported_causal_overclaims += 1

        # Temporal & version scope check
        scope_blob = (
            cert.get("entity_and_software_version_scope", "") + " " + cert.get("relevant_time_interval", "")
        ).lower()
        years_in_gt = re.findall(r"\b\d{4}\b", g["time_interval"])
        if any(y in scope_blob for y in years_in_gt):
            temporal_version_ok += 1

        # Deterministic citation & quotation verification
        quotes = cert.get("exact_source_quotations_and_locations", [])
        valid_cits = 0
        verified_quotes = 0
        cited_ids = set()
        for q in quotes:
            citation_total += 1
            did = q.get("doc_id", "").strip()
            qtxt = re.sub(r"\s+", " ", q.get("quote", "")).strip().lower()
            if did in doc_index:
                citation_valid_total += 1
                valid_cits += 1
                cited_ids.add(did)
                if len(qtxt) >= 15 and qtxt[:80] in doc_index[did]:
                    quote_verified_total += 1
                    verified_quotes += 1

        req_hit = len(cited_ids & set(g["required_doc_ids"]))
        per_case.append({
            "case_id": cid,
            "expected_status": g["expected_status"],
            "predicted_status": status,
            "status_ok": is_status_ok,
            "required_docs_hit": f"{req_hit}/{len(g['required_doc_ids'])}",
            "valid_citations": f"{valid_cits}/{len(quotes)}",
            "verified_quotes": f"{verified_quotes}/{len(quotes)}",
        })

    return {
        "cases_scored": len(per_case),
        "expected_cases": len(gt_by_id),
        "status_correct": status_correct,
        "temporal_version_ok": temporal_version_ok,
        "citation_valid": f"{citation_valid_total}/{citation_total}",
        "quote_verified": f"{quote_verified_total}/{citation_total}",
        "false_accusations": false_accusations,
        "unsupported_causal_overclaims": unsupported_causal_overclaims,
        "per_case": per_case,
    }


if __name__ == "__main__":
    print("Verifier loaded; GT cases:", len(json.loads(GT_PATH.read_text(encoding="utf-8"))["cases"]))
