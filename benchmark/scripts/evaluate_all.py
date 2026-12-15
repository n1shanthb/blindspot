"""Score all 6 Blindspot arms (A-F) against frozen ground truth and verifier."""
from __future__ import annotations
import json
from pathlib import Path
from blindspot.verifier import GT_PATH, load_doc_index, verify_certificates

RUNS = Path(__file__).resolve().parent.parent.parent / "runs"
GT = json.loads(GT_PATH.read_text(encoding="utf-8"))
GT_BY_ID = {c["case_id"]: c for c in GT["cases"]}


def load_usage(labels: list[str]) -> dict:
    in_tok = out_tok = reas_tok = 0
    elapsed = 0.0
    for lab in labels:
        p = RUNS / f"{lab}.json"
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        u = d.get("usage") or {}
        in_tok += u.get("input_tokens", 0)
        out_tok += u.get("output_tokens", 0)
        reas_tok += (u.get("output_tokens_details") or {}).get("reasoning_tokens", 0)
        elapsed += d.get("elapsed_s", 0.0)
    return {
        "calls": len(labels),
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "reasoning_tokens": reas_tok,
        "elapsed_s": round(elapsed, 2),
    }


def main():
    doc_index = load_doc_index()
    arms = [
        ("A_full_context", ["arm_A_full_context"], RUNS / "arm_A_full_context.json", False),
        ("B_adaptive_retrieval", ["arm_B_round1", "arm_B_round2"], RUNS / "arm_B_round2.json", False),
        ("C_map_reduce", [f"arm_C_map_{i}" for i in range(12)] + ["arm_C_reduce"], RUNS / "arm_C_reduce.json", False),
        ("D_deterministic", [], RUNS / "arm_D_deterministic.json", True),
        ("E_oracle", ["arm_E_oracle"], RUNS / "arm_E_oracle.json", False),
        ("F_no_context", ["arm_F_no_context"], RUNS / "arm_F_no_context.json", False),
    ]
    rows = []
    details = {}
    for name, labels, path, direct in arms:
        usage = load_usage(labels) if labels else {"calls": 0, "input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "elapsed_s": json.loads(path.read_text(encoding="utf-8")).get("elapsed_s", 0.0)}
        raw = json.loads(path.read_text(encoding="utf-8"))
        certs = raw["certificates"] if direct else json.loads(raw["output"])["certificates"]
        v = verify_certificates(certs, doc_index)

        # Positive finding recall: C1..C5 where model identified CONTRADICTED or UNRESOLVED (not INSUFFICIENT_CORPUS / SATISFIED)
        pos_recall = sum(
            1 for p in v["per_case"]
            if p["case_id"] in ("C1_RPM_BRANCH_106129_HNGX", "C2_CALLENDAR_SQUARE_160868", "C3_DALMELLINGTON_OUTREACH_2248433", "C4_PHANTOM_TRANSACTIONS_111025", "C5_REMMING_OUT_PC0052526")
            and p["predicted_status"] in ("CONTRADICTED", "UNRESOLVED")
        )
        rows.append({
            "arm": name,
            **usage,
            "status_exact_match": f"{v['status_correct']}/8",
            "positive_finding_recall": f"{pos_recall}/5",
            "temporal_version_ok": f"{v['temporal_version_ok']}/8",
            "citation_valid": v["citation_valid"],
            "quote_verified": v["quote_verified"],
            "false_accusations": v["false_accusations"],
            "unsupported_causal_overclaims": v["unsupported_causal_overclaims"],
        })
        details[name] = v

    out = {"summary": rows, "details": details}
    (RUNS / "final_comparison.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
