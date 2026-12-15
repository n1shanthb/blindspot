"""Section 4 & 5: Stronger Map-Reduce (Arm C2) and genuinely blind Deterministic (Arm D_blind)."""
from __future__ import annotations
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from blindspot import transport
from run_arms import _bm25_rank, load_cases, load_corpus_docs
from blindspot.verifier import OUTPUT_PROPS
from blindspot.verifier_v2 import GT_V2_PATH, load_corpus_records, rescore_v2

BASE = Path(__file__).resolve().parent.parent.parent
RUNS = BASE / "runs"
transport.OUTPUT = RUNS


def run_arm_d_blind() -> dict:
    """Genuinely blind deterministic reconciliation (NO access to required_doc_ids)."""
    t0 = time.monotonic()
    gt_v2 = json.loads(GT_V2_PATH.read_text(encoding="utf-8"))
    docs = load_corpus_docs()
    certs = []
    for c in gt_v2["cases"]:
        q = [c["entity_scope"], c["time_interval"], c["claim_under_investigation"]]
        top_docs = _bm25_rank(docs, q, top_k=3)
        joined = " ".join(d["text"] for d in top_docs).lower()
        quotes = []
        for d in top_docs:
            # Find first sentence/line matching an entity token
            snip = re.sub(r"\s+", " ", d["text"][120:280]).strip()
            quotes.append({"doc_id": d["id"], "quote": snip[:100]})

        if "design specification" in joined or "procedure" in joined and "known software problem" not in joined:
            status = "INSUFFICIENT_CORPUS"
        elif "known software problem" in joined or "s/w fix available" in joined or "avoidance action supplied" in joined:
            status = "CONTRADICTED"
        elif "no fault in product" in joined:
            status = "UNRESOLVED"
        else:
            status = "INSUFFICIENT_CORPUS"

        certs.append({
            "case_id": c["case_id"],
            "claim_under_investigation": c["claim_under_investigation"],
            "entity_and_software_version_scope": f"{c['entity_scope']} ({c['software_version_scope']})",
            "relevant_time_interval": c["time_interval"],
            "defect_exists": status in ("CONTRADICTED", "UNRESOLVED"),
            "potential_branch_impact": status in ("CONTRADICTED", "UNRESOLVED"),
            "version_period_applicable": True,
            "individual_causation_proven": False,
            "supporting_evidence": [d["id"] for d in top_docs],
            "contradictory_evidence": [],
            "missing_evidence": ["Blind BM25+regex heuristic only; no semantic entailment"],
            "alternative_explanations": [],
            "exact_source_quotations_and_locations": quotes,
            "final_epistemic_status": status,
        })
    elapsed = round(time.monotonic() - t0, 3)
    res = {"arm": "D_blind_deterministic", "elapsed_s": elapsed, "certificates": certs}
    (RUNS / "arm_D_blind.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


def run_arm_c2_stronger_map_reduce() -> dict:
    """Stronger Map-Reduce: preserves complete spans, IDs, amounts, versions, dates, and retrieves full docs for Reducer."""
    _, task = load_cases()
    docs = load_corpus_docs()
    by_id = {d["id"]: d for d in docs}
    key = transport.getkey()

    chunks, cur, cur_tok = [], [], 0
    for d in docs:
        if cur and cur_tok + d["tokens"] > 210000:
            chunks.append(cur)
            cur = []
            cur_tok = 0
        cur.append(d)
        cur_tok += d["tokens"]
    if cur:
        chunks.append(cur)

    map_schema = {
        "extracted_records": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "doc_id", "case_ids_potentially_relevant", "incident_and_kel_ids",
                    "monetary_amounts", "software_version", "dates", "evidence_relationship",
                    "contradictions_or_unresolved_refs", "complete_verbatim_span",
                ],
                "properties": {
                    "doc_id": {"type": "string"},
                    "case_ids_potentially_relevant": {"type": "array", "items": {"type": "string"}},
                    "incident_and_kel_ids": {"type": "array", "items": {"type": "string"}},
                    "monetary_amounts": {"type": "array", "items": {"type": "string"}},
                    "software_version": {"type": "string"},
                    "dates": {"type": "array", "items": {"type": "string"}},
                    "evidence_relationship": {"type": "string"},
                    "contradictions_or_unresolved_refs": {"type": "string"},
                    "complete_verbatim_span": {"type": "string"},
                },
            },
        }
    }

    def _map(item):
        i, ch = item
        p = (
            "Extract ONLY documents in this chunk that are relevant to any of the 8 cases below.\n"
            "STRICT RULES FOR MAP WORKER:\n"
            "1. NEVER emit 'NONE' or chunk-level absence statements; if a case has no documents in this chunk, simply omit it.\n"
            "2. Preserve COMPLETE verbatim source spans (2-5 sentences), ALL incident/PEAK/KEL/FAD IDs, monetary amounts, software versions, dates, unresolved references, and contradictory records.\n\n"
            + task + "\n\n--- CHUNK ---\n" + "\n\n".join(d["text"] for d in ch)
        )
        return transport.invoke(f"arm_C2_map_{i}", p, map_schema, key, limit=24000, hard=480)

    with ThreadPoolExecutor(max_workers=2) as ex:
        map_runs = list(ex.map(_map, enumerate(chunks)))

    all_recs = []
    retrieved_ids = set()
    for r in map_runs:
        if r.get("output"):
            try:
                recs = json.loads(r["output"]).get("extracted_records", [])
                all_recs.extend(recs)
                for rec in recs:
                    did = rec.get("doc_id", "").strip()
                    if did in by_id:
                        retrieved_ids.add(did)
            except Exception:
                pass

    # Allow Reducer to inspect full original passages for all cited doc_ids (capped safely at ~400K tokens)
    full_docs_block = []
    tok_budget = 0
    for did in sorted(retrieved_ids):
        d = by_id[did]
        if tok_budget + d["tokens"] <= 420000:
            full_docs_block.append(d["text"])
            tok_budget += d["tokens"]

    p_red = (
        f"{task}\n\n"
        "NOTE ON EPISTEMIC ACCURACY:\n"
        "- A design specification or procedure proves a control is documented, NOT that it operated in runtime branch accounts (mark INSUFFICIENT_CORPUS unless runtime logs exist).\n"
        "- Do NOT equate PEAK defect attribution or shared symptoms across releases with proven individual branch-ledger causation (`individual_causation_proven: false` unless independent ledger/ARQ reconstruction exists).\n\n"
        f"--- MAP EXTRACTIONS ({len(all_recs)} records) ---\n{json.dumps(all_recs, indent=1)}\n\n"
        f"--- RETRIEVED ORIGINAL PASSAGES ({len(full_docs_block)} documents) ---\n" + "\n\n".join(full_docs_block)
    )
    red = transport.invoke("arm_C2_reduce", p_red, OUTPUT_PROPS, key, limit=48000, hard=660)
    return {"chunks": len(chunks), "retrieved_docs": len(full_docs_block), "reduce": red}


if __name__ == "__main__":
    d_res = run_arm_d_blind()
    docs = load_corpus_records()
    gt_v2 = json.loads(GT_V2_PATH.read_text(encoding="utf-8"))
    print("D_blind v2:", json.dumps({k: v for k, v in rescore_v2("D_blind", d_res["certificates"], docs, gt_v2).items() if k != "per_case"}, indent=2))
    run_arm_c2_stronger_map_reduce()
