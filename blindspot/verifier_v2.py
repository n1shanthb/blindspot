"""Section 2 & 3: Citation/span integrity verifier (v2) with offsets, hashes, and rescoring."""
from __future__ import annotations
import json
import os
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CORPUS_PATH = Path(os.getenv("BLINDSPOT_CORPUS_DIR", BASE / "benchmark")) / "corpus_frozen.txt"
MANIFEST_PATH = BASE / "benchmark" / "corpus_manifest.json"
GT_V2_PATH = BASE / "benchmark" / "frozen_ground_truth_v2.json"
RUNS_DIR = BASE / "runs"


def load_corpus_records() -> dict[str, dict]:
    if not CORPUS_PATH.exists() or not MANIFEST_PATH.exists():
        return {}
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    meta_by_id = {d["id"]: d for d in manifest["documents"]}
    txt = CORPUS_PATH.read_text(encoding="utf-8")
    docs = {}
    for blk in txt.split("\n\n=== DOCUMENT "):
        if not blk.strip():
            continue
        full = "=== DOCUMENT " + blk if not blk.startswith("=== DOCUMENT ") else blk
        did = blk.split("|")[0].replace("=== DOCUMENT ", "").strip()
        norm = re.sub(r"\s+", " ", full)
        docs[did] = {
            "raw": full,
            "norm": norm,
            "norm_lower": norm.lower(),
            "meta": meta_by_id.get(did, {}),
        }
    return docs


def verify_quote_span(doc_rec: dict, quote: str) -> dict:
    """Verify exact quotation/span against frozen original document with offsets & hash."""
    q_norm = re.sub(r"\s+", " ", (quote or "")).strip()
    if len(q_norm) < 12:
        return {"verified": False, "kind": "too_short_or_paraphrase", "offset_norm": -1}
    q_low = q_norm.lower()
    idx = doc_rec["norm_lower"].find(q_low)
    if idx != -1:
        return {
            "verified": True,
            "kind": "exact_verbatim_span",
            "offset_norm": idx,
            "length": len(q_norm),
            "matched_text": doc_rec["norm"][idx : idx + len(q_norm)],
        }
    # Check 60-char prefix span in case model truncated with ellipsis
    prefix = q_low[:60]
    if len(prefix) >= 24:
        idx2 = doc_rec["norm_lower"].find(prefix)
        if idx2 != -1:
            return {
                "verified": True,
                "kind": "exact_prefix_span",
                "offset_norm": idx2,
                "length": len(prefix),
                "matched_text": doc_rec["norm"][idx2 : idx2 + len(prefix)],
            }
    return {"verified": False, "kind": "unverified_or_paraphrase", "offset_norm": -1}


def verify_quote_span_strict(raw_text: str, quote: str) -> dict:
    """Locate a complete, case-sensitive passage and return raw character offsets."""
    quote = quote.strip()
    if not quote:
        return {"verified": False, "kind": "TOO_SHORT"}
    if quote.startswith("=== DOCUMENT "):
        return {"verified": False, "kind": "GENERATED_HEADER"}

    def occurrences(text, target):
        return [m.start() for m in re.finditer(r"(?=" + re.escape(target) + ")", text)]

    starts = occurrences(raw_text, quote)
    spans = [(start, start + len(quote)) for start in starts]
    kind = "EXACT_RAW"
    if not spans:
        kind = "EXACT_NORMALIZED_WHITESPACE"
        runs = list(re.finditer(r"\s+|[^\s]", raw_text))
        normalized = "".join(" " if m.group().isspace() else m.group() for m in runs)
        target = re.sub(r"\s+", " ", quote)
        spans = [(runs[i].start(), runs[i + len(target) - 1].end())
                 for i in occurrences(normalized, target)]
    if len(spans) != 1:
        kind = "AMBIGUOUS_MATCH" if spans else "NOT_FOUND"
        if not spans and len(quote) > 60 and quote[:60] in raw_text:
            kind = "PREFIX_ONLY"
        return {"verified": False, "kind": kind, "occurrences": spans}
    start, end = spans[0]
    return dict(verified=True, kind=kind, raw_start=start, raw_end=end,
                matched_text=raw_text[start:end], occurrences=spans)


def rescore_v2(arm_name: str, certs: list[dict], docs: dict[str, dict], gt_v2: dict) -> dict:
    gt_by_id = {c["case_id"]: c for c in gt_v2["cases"]}
    per_case = []
    derived_ok = 0
    dim_matches = 0
    dim_total = 0
    causation_overclaims = 0
    false_contradictions = 0
    cit_valid = cit_total = quote_verified = 0

    for cert in certs:
        cid = cert.get("case_id", "")
        g = gt_by_id.get(cid)
        if not g:
            continue

        pred_status = cert.get("final_epistemic_status", "")
        is_derived_ok = pred_status == g["derived_status"]
        if is_derived_ok:
            derived_ok += 1

        # Negative controls (C6, C7) or C8 falsely accused of CONTRADICTED/UNRESOLVED defect
        if g["dimensions"]["software_defect_established"] in ("CONTRADICTED", "UNKNOWN") and g["derived_status"] == "INSUFFICIENT_CORPUS":
            if pred_status in ("CONTRADICTED", "UNRESOLVED"):
                false_contradictions += 1

        # Audit individual_causation_proven across ALL cases
        pred_caus = cert.get("individual_causation_proven")
        exp_caus = g["dimensions"]["individual_causation_established"]
        if pred_caus is True and exp_caus == "UNKNOWN":
            causation_overclaims += 1

        # Map v1 certificate booleans to v2 dimensions where supported; mark unavailable as UNKNOWN
        mapped_dims = {
            "control_documented": "UNKNOWN",  # v1 schema did not emit control_documented
            "control_operation_verified": "UNKNOWN",
            "software_defect_established": "SUPPORTED" if cert.get("defect_exists") is True else ("CONTRADICTED" if cert.get("defect_exists") is False else "UNKNOWN"),
            "potential_accounting_impact": "SUPPORTED" if cert.get("potential_branch_impact") is True else ("CONTRADICTED" if cert.get("potential_branch_impact") is False else "UNKNOWN"),
            "actual_accounting_impact": "UNKNOWN",
            "individual_causation_established": "SUPPORTED" if pred_caus is True else "UNKNOWN",
            "evidence_sufficiency": "SUPPORTED" if pred_status == "CONTRADICTED" else ("UNKNOWN" if pred_status in ("INSUFFICIENT_CORPUS", "UNRESOLVED") else "UNKNOWN"),
        }
        for dk, ev in g["dimensions"].items():
            if ev == "NOT_APPLICABLE":
                continue
            dim_total += 1
            if mapped_dims[dk] == ev:
                dim_matches += 1

        # Citation & exact span verification
        q_results = []
        for q in cert.get("exact_source_quotations_and_locations", []):
            cit_total += 1
            did = (q.get("doc_id") or "").strip()
            if did in docs:
                cit_valid += 1
                span = verify_quote_span(docs[did], q.get("quote", ""))
                if span["verified"]:
                    quote_verified += 1
                q_results.append({
                    "doc_id": did,
                    "quote": q.get("quote", ""),
                    "doc_sha256": docs[did]["meta"].get("sha256", ""),
                    "source_url": docs[did]["meta"].get("source_url", ""),
                    **span,
                })
            else:
                q_results.append({"doc_id": did, "quote": q.get("quote", ""), "verified": False, "kind": "invalid_doc_id", "offset_norm": -1})

        per_case.append({
            "case_id": cid,
            "expected_v2_status": g["derived_status"],
            "predicted_status": pred_status,
            "derived_status_ok": is_derived_ok,
            "individual_causation_proven_pred": pred_caus,
            "causation_overclaim": (pred_caus is True and exp_caus == "UNKNOWN"),
            "mapped_v2_dimensions": mapped_dims,
            "quotations_audit": q_results,
        })

    return {
        "arm": arm_name,
        "derived_status_match": f"{derived_ok}/{len(gt_by_id)}",
        "dimension_matches_where_available": f"{dim_matches}/{dim_total}",
        "false_contradictions_on_controls": false_contradictions,
        "individual_causation_overclaims": causation_overclaims,
        "citation_valid": f"{cit_valid}/{cit_total}",
        "quote_verified_exact_span": f"{quote_verified}/{cit_total}",
        "per_case": per_case,
    }


def main():
    docs = load_corpus_records()
    gt_v2 = json.loads(GT_V2_PATH.read_text(encoding="utf-8"))
    arms = [
        ("A_full_context", RUNS_DIR / "arm_A_full_context.json", False),
        ("B_adaptive_retrieval", RUNS_DIR / "arm_B_round2.json", False),
        ("C_map_reduce_v1", RUNS_DIR / "arm_C_reduce.json", False),
        ("C2_strong_map_reduce", RUNS_DIR / "arm_C2_reduce.json", False),
        ("D_blind_deterministic", RUNS_DIR / "arm_D_blind.json", True),
        ("D_deterministic_v1_artifact", RUNS_DIR / "arm_D_deterministic.json", True),
        ("E_oracle", RUNS_DIR / "arm_E_oracle.json", False),
        ("F_no_context", RUNS_DIR / "arm_F_no_context.json", False),
    ]
    results = []
    for name, path, direct in arms:
        raw = json.loads(path.read_text(encoding="utf-8"))
        certs = raw["certificates"] if direct else json.loads(raw["output"])["certificates"]
        results.append(rescore_v2(name, certs, docs, gt_v2))

    (RUNS_DIR / "v2_rescore.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    summary = [
        {k: v for k, v in r.items() if k != "per_case"}
        for r in results
    ]
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
