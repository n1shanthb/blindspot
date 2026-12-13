"""Phase 5: Small-corpus compiler strategy comparison on GridPulse (16 docs, 8 claims)."""
import json
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import transport
from blindspot.ingest import assemble_global_context, ingest_documents
from blindspot.recovery_pipeline import (
    VerifiedEvidenceRegistry,
    _admit_claim_entry,
    _compile_batch,
    build_claim_contract_from_dict,
    validate_compilation_coverage,
)

RUNS = BASE / "runs"
CORPUS = BASE / "test_corpus_gridpulse"


def load_gridpulse():
    raw_docs = []
    from blindspot.ingest import extract_document_text
    import base64
    for p in sorted(CORPUS.iterdir()):
        if p.name == "frozen_expected_outcomes.json":
            continue
        if p.suffix.lower() in (".pdf", ".docx"):
            raw_docs.append({"id": p.name, "filename": p.name, "title": p.name, "content_base64": base64.b64encode(p.read_bytes()).decode("ascii")})
        else:
            raw_docs.append({"id": p.name, "filename": p.name, "title": p.name, "text": p.read_text(encoding="utf-8")})
    ing = ingest_documents(raw_docs)
    ctx, _, _ = assemble_global_context(ing["documents"])
    import re
    doc_map = {
        d["id"]: {
            "raw": d["text"],
            "norm": re.sub(r"\s+", " ", f"=== DOCUMENT {d['id']} | TITLE: {d['title']} | YEARS: {','.join(d.get('years', []))} ===\n{d['text']}"),
            "norm_lower": re.sub(r"\s+", " ", f"=== DOCUMENT {d['id']} | TITLE: {d['title']} | YEARS: {','.join(d.get('years', []))} ===\n{d['text']}").lower(),
            "meta": d,
        }
        for d in ing["documents"]
    }
    gt = json.loads((CORPUS / "frozen_expected_outcomes.json").read_text(encoding="utf-8"))
    contracts = [
        build_claim_contract_from_dict({
            "claim_id": c["id"],
            "proposition": c["topic"],
            "subject_entity": c["topic"],
            "predicate": "supported_or_refuted",
            "asserted_condition": c["topic"],
            "time_scope": "2024",
            "claim_type": "requirement_fulfillment",
            "quantifiers": "timestamp_event",
        })
        for c in gt["cases"]
    ]
    return contracts, ctx, doc_map


def summarize(name, contracts, doc_map, calls):
    reg = VerifiedEvidenceRegistry(doc_map)
    claims_by_id = {}
    in_tok = out_tok = reas_tok = 0
    elapsed = 0.0
    finishes = []
    for r in calls:
        u = r.get("usage") or {}
        in_tok += u.get("input_tokens", 0)
        out_tok += u.get("output_tokens", 0)
        reas_tok += (u.get("output_tokens_details") or {}).get("reasoning_tokens", 0)
        elapsed += r.get("elapsed_s", 0)
        finishes.append(r.get("finish_reason") or r.get("status"))
        if r.get("output"):
            try:
                cmap = json.loads(r["output"]).get("claims_by_id", {})
                for cid, entry in cmap.items():
                    claims_by_id[cid] = entry
                    _admit_claim_entry(cid, entry, reg, stage=name)
            except Exception:
                pass
    cov = validate_compilation_coverage(contracts, claims_by_id, reg)
    covered = sum(1 for v in cov.values() if v["state"] in ("COMPLETE_WITH_EVIDENCE", "EXPLICIT_NO_EVIDENCE_FOUND"))
    with_ev = sum(1 for v in cov.values() if v["verified_count"] > 0)
    atoms = reg.all_atoms()
    ver_atoms = sum(1 for a in atoms if a["verified"])
    return {
        "strategy": name,
        "calls": len(calls),
        "claims_covered": f"{covered}/{len(contracts)}",
        "claims_with_verified_ev": f"{with_ev}/{len(contracts)}",
        "verified_atoms": f"{ver_atoms}/{len(atoms)}",
        "input_tokens": in_tok,
        "reasoning_tokens": reas_tok,
        "visible_output_tokens": out_tok - reas_tok,
        "elapsed_s": round(elapsed, 2),
        "finishes": finishes,
        "coverage": {k: v["state"] for k, v in cov.items()},
    }


def main():
    key = transport.getkey()
    transport.OUTPUT = RUNS
    contracts, ctx, doc_map = load_gridpulse()

    results = []
    # Strategy B: Fixed claim-indexed required output schema (all 8 claims in 1 call)
    r_b = _compile_batch(contracts, ctx, key, "phase5_B_claim_indexed")
    results.append(summarize("B_claim_indexed_1call", contracts, doc_map, [r_b]))

    # Strategy D: 4-claim batches (2 calls of 4 claims)
    r_d1 = _compile_batch(contracts[:4], ctx, key, "phase5_D_batch1")
    r_d2 = _compile_batch(contracts[4:], ctx, key, "phase5_D_batch2")
    results.append(summarize("D_4claim_batches", contracts, doc_map, [r_d1, r_d2]))

    (RUNS / "phase5_compiler_bench.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
