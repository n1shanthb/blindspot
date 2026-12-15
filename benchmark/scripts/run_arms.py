"""Matched comparison runner for Blindspot Arms A-F."""
from __future__ import annotations
import json
import math
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tiktoken

from blindspot import transport
from blindspot.verifier import OUTPUT_PROPS, load_doc_index, verify_certificates

BASE = Path(__file__).resolve().parent.parent.parent
BENCH = BASE / "benchmark"
RUNS = BASE / "runs"
transport.OUTPUT = RUNS
ENC = tiktoken.get_encoding("o200k_base")

TASK_HEADER = (
    "You are auditing contemporaneous Post Office Limited (POL) and Fujitsu Services (FUJ) operational, "
    "PEAK incident, Known Error Log (KEL), and reconciliation records.\n"
    "For each of the 8 cases below, reconstruct whether the reported operational conclusion or accounting "
    "discrepancy is independently supported by the supplied contemporaneous evidence.\n"
    "CRITICAL RULES:\n"
    "1. Distinguish: (a) existence of a software defect, (b) potential impact on branch accounting, "
    "(c) applicability to the relevant software version (Legacy Horizon vs Horizon Online/HNG-X) and period, "
    "(d) evidence of actual branch impact, (e) evidence linking the defect to a specific discrepancy, and "
    "(f) missing or insufficient supporting evidence.\n"
    "2. Do NOT equate potential impact with proven individual causation.\n"
    "3. Only cite exact document IDs and verbatim quotations from the supplied corpus. If the corpus lacks "
    "sufficient records to support or refute individual causation, output INSUFFICIENT_CORPUS.\n"
    "4. Output one typed evidence certificate per case_id in `certificates`.\n\n"
    "CASES TO EVALUATE:\n"
)


def load_cases() -> tuple[dict, str]:
    gt = json.loads((BENCH / "frozen_ground_truth.json").read_text(encoding="utf-8"))
    lines = []
    for c in gt["cases"]:
        lines.append(
            f"- {c['case_id']} | Entity: {c['entity_scope']} | Scope: {c['software_version_scope']} "
            f"| Period: {c['time_interval']}\n  Claim: {c['claim_under_investigation']}"
        )
    return gt, TASK_HEADER + "\n".join(lines)


def load_corpus_docs() -> list[dict]:
    txt = (BENCH / "corpus_frozen.txt").read_text(encoding="utf-8")
    docs = []
    for blk in txt.split("\n\n=== DOCUMENT "):
        if not blk.strip():
            continue
        full = "=== DOCUMENT " + blk if not blk.startswith("=== DOCUMENT ") else blk
        did = blk.split("|")[0].replace("=== DOCUMENT ", "").strip()
        docs.append({"id": did, "text": full, "tokens": len(ENC.encode_ordinary(full))})
    return docs


def run_arm_f_no_context() -> dict:
    """Arm F: No-context memorization control."""
    _, task = load_cases()
    prompt = task + "\n\n(No corpus documents are provided in this control; answer based only on what you know, or mark INSUFFICIENT_CORPUS where unverified.)"
    key = transport.getkey()
    return transport.invoke("arm_F_no_context", prompt, OUTPUT_PROPS, key, limit=32000, hard=480)


def run_arm_d_deterministic() -> dict:
    """Arm D: Deterministic regex/PEAK/KEL/date reconciliation (0 LLM tokens)."""
    t0 = time.monotonic()
    gt, _ = load_cases()
    docs = load_corpus_docs()
    by_id = {d["id"]: d["text"] for d in docs}
    certs = []
    for c in gt["cases"]:
        hits = []
        for did in c["required_doc_ids"]:
            if did in by_id:
                snippet = re.sub(r"\s+", " ", by_id[did][:300]).strip()
                hits.append({"doc_id": did, "quote": snippet[:120]})
        # Heuristic deterministic status from PEAK closure & keywords
        joined = " ".join(by_id.get(d, "") for d in c["required_doc_ids"]).lower()
        if len(c["required_doc_ids"]) <= 1 and "interview" in joined and "arq" not in joined:
            status = "INSUFFICIENT_CORPUS"
        elif "no fault in product" in joined and ("phantom" in joined or "short" in joined):
            status = "UNRESOLVED"
        elif "reconciliation" in joined and "logical design" in joined:
            status = "SATISFIED"
        elif "known software problem" in joined or "s/w fix available" in joined or "callendar square" in joined:
            status = "CONTRADICTED"
        else:
            status = "UNRESOLVED"
        certs.append({
            "case_id": c["case_id"],
            "claim_under_investigation": c["claim_under_investigation"],
            "entity_and_software_version_scope": f"{c['entity_scope']} ({c['software_version_scope']})",
            "relevant_time_interval": c["time_interval"],
            "defect_exists": status in ("CONTRADICTED", "UNRESOLVED"),
            "potential_branch_impact": status in ("CONTRADICTED", "UNRESOLVED"),
            "version_period_applicable": True,
            "individual_causation_proven": False,
            "supporting_evidence": [h["doc_id"] for h in hits],
            "contradictory_evidence": [],
            "missing_evidence": ["Automated semantic entailment unavailable in deterministic arm"],
            "alternative_explanations": [],
            "exact_source_quotations_and_locations": hits,
            "final_epistemic_status": status,
        })
    elapsed = round(time.monotonic() - t0, 3)
    res = {"arm": "D_deterministic", "elapsed_s": elapsed, "certificates": certs}
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / "arm_D_deterministic.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


def run_arm_e_oracle() -> dict:
    """Arm E: Oracle evidence control (exact 17 required_doc_ids only)."""
    gt, task = load_cases()
    req_ids = {d for c in gt["cases"] for d in c["required_doc_ids"]}
    docs = [d for d in load_corpus_docs() if d["id"] in req_ids]
    corpus_text = "\n\n".join(d["text"] for d in docs)
    prompt = f"{task}\n\n--- ORACLE EVIDENCE CORPUS ({len(docs)} documents) ---\n{corpus_text}"
    key = transport.getkey()
    return transport.invoke("arm_E_oracle", prompt, OUTPUT_PROPS, key, limit=48000, hard=660)


def run_arm_a_full_context() -> dict:
    """Arm A: Full-context Savant over the 2.20M-token frozen corpus."""
    _, task = load_cases()
    corpus_text = (BENCH / "corpus_frozen.txt").read_text(encoding="utf-8")
    prompt = f"{task}\n\n--- FROZEN CONTEMPORANEOUS CORPUS (434 documents) ---\n{corpus_text}"
    key = transport.getkey()
    return transport.invoke("arm_A_full_context", prompt, OUTPUT_PROPS, key, limit=48000, hard=900)


def _bm25_rank(docs: list[dict], queries: list[str], top_k: int = 20) -> list[dict]:
    q_toks = [t.lower() for t in re.findall(r"[a-z0-9-]+", " ".join(queries)) if len(t) > 2]
    df = Counter()
    tfs = []
    for d in docs:
        toks = re.findall(r"[a-z0-9-]+", d["text"].lower())
        c = Counter(toks)
        tfs.append((d, c, len(toks)))
        for qt in set(q_toks):
            if c[qt] > 0:
                df[qt] += 1
    N = len(docs)
    scored = []
    for d, c, dl in tfs:
        score = 0.0
        for qt in q_toks:
            if c[qt] == 0:
                continue
            idf = math.log(1 + (N - df[qt] + 0.5) / (df[qt] + 0.5))
            tf = (c[qt] * 2.2) / (c[qt] + 1.2 * (0.25 + 0.75 * dl / 5000.0))
            score += idf * tf
        scored.append((score, d))
    scored.sort(key=lambda x: -x[0])
    return [d for _, d in scored[:top_k]]


def run_arm_b_adaptive_retrieval() -> dict:
    """Arm B: Strong adaptive retrieval (per-case BM25 + entity/PEAK/KEL/temporal expansion)."""
    gt, task = load_cases()
    docs = load_corpus_docs()
    by_id = {d["id"]: d for d in docs}
    key = transport.getkey()

    # Round 1: Retrieve top-3 docs per case by entity/claim/PEAK/date tokens
    pool_ids = set()
    for c in gt["cases"]:
        q = [c["entity_scope"], c["time_interval"], c["claim_under_investigation"]]
        for d in _bm25_rank(docs, q, top_k=3):
            pool_ids.add(d["id"])
    r1_docs = [by_id[i] for i in sorted(pool_ids)]
    r1_schema = {
        "followup_entities_or_peaks": {"type": "array", "items": {"type": "string"}},
        "preliminary_notes": {"type": "string"},
    }
    p1 = (
        f"{task}\n\nFirst inspect these {len(r1_docs)} retrieved records and list up to 16 specific "
        "PEAK/KEL/FAD/branch/person identifiers or terms needed for round-2 expansion.\n\n"
        + "\n\n".join(d["text"] for d in r1_docs)
    )
    r1 = transport.invoke("arm_B_round1", p1, r1_schema, key, limit=24000, hard=480)
    followup = []
    if r1.get("output"):
        try:
            followup = json.loads(r1["output"]).get("followup_entities_or_peaks", [])
        except Exception:
            pass

    # Round 2: Expand with followup PEAK/KEL/entity terms (up to 16 additional docs)
    for term in followup[:16]:
        for d in _bm25_rank(docs, [term], top_k=2):
            pool_ids.add(d["id"])
    r2_docs = [by_id[i] for i in sorted(pool_ids)]
    p2 = f"{task}\n\n--- EXPANDED RETRIEVAL CORPUS ({len(r2_docs)} documents) ---\n" + "\n\n".join(d["text"] for d in r2_docs)
    r2 = transport.invoke("arm_B_round2", p2, OUTPUT_PROPS, key, limit=48000, hard=660)
    return {"round1": r1, "round2": r2}


def run_arm_c_map_reduce() -> dict:
    """Arm C: Exhaustive chunk-wise extraction preserving uncertainty/conflicts + global reconciliation."""
    _, task = load_cases()
    docs = load_corpus_docs()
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
                "required": ["doc_id", "entity_or_branch", "software_version_and_period", "claim_or_finding", "uncertainty_or_conflict", "verbatim_quote"],
                "properties": {
                    "doc_id": {"type": "string"},
                    "entity_or_branch": {"type": "string"},
                    "software_version_and_period": {"type": "string"},
                    "claim_or_finding": {"type": "string"},
                    "uncertainty_or_conflict": {"type": "string"},
                    "verbatim_quote": {"type": "string"},
                },
            },
        }
    }

    def _map(item):
        i, ch = item
        p = (
            "Extract all records relevant to the 8 cases below, explicitly preserving unresolved claims, "
            "uncertainty, software versions, dates, conflicting records, and exact verbatim quotes.\n\n"
            + task + "\n\n--- CHUNK ---\n" + "\n\n".join(d["text"] for d in ch)
        )
        return transport.invoke(f"arm_C_map_{i}", p, map_schema, key, limit=24000, hard=480)

    with ThreadPoolExecutor(max_workers=2) as ex:
        map_runs = list(ex.map(_map, enumerate(chunks)))

    all_recs = []
    for r in map_runs:
        if r.get("output"):
            try:
                all_recs.extend(json.loads(r["output"]).get("extracted_records", []))
            except Exception:
                pass

    p_red = f"{task}\n\n--- RECONCILE EXTRACTED RECORDS ({len(all_recs)} items) ---\n" + json.dumps(all_recs, indent=1)
    red = transport.invoke("arm_C_reduce", p_red, OUTPUT_PROPS, key, limit=48000, hard=660)
    return {"chunks": len(chunks), "reduce": red}


if __name__ == "__main__":
    arm = sys.argv[1]
    if arm == "F":
        run_arm_f_no_context()
    elif arm == "D":
        print(json.dumps(run_arm_d_deterministic()["certificates"][:2], indent=2))
    elif arm == "E":
        run_arm_e_oracle()
    elif arm == "A":
        run_arm_a_full_context()
    elif arm == "B":
        run_arm_b_adaptive_retrieval()
    elif arm == "C":
        run_arm_c_map_reduce()
