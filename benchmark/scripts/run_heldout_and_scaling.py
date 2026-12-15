"""Priority 4 (Held-Out H1-H8) and Priority 5 (Context Scaling 500K/1M/2M/3M) runner."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
BENCH = BASE / "benchmark"
RUNS = BASE / "runs"

from blindspot import transport
from blindspot.pipeline_v2 import derive_status_deterministic, run_stage_cd_review, score_adjudicated, stage_b_verify
from run_arms import _bm25_rank
from blindspot.verifier import OUTPUT_PROPS
from blindspot.verifier_v2 import verify_quote_span

transport.OUTPUT = RUNS

HELDOUT_GT_PATH = BENCH / "frozen_heldout_ground_truth_v2.json"


def load_docs_from_file(path: Path) -> tuple[str, dict[str, dict], list[dict]]:
    txt = path.read_text(encoding="utf-8")
    docs_map = {}
    docs_list = []
    for blk in txt.split("\n\n=== DOCUMENT "):
        if not blk.strip():
            continue
        full = "=== DOCUMENT " + blk if not blk.startswith("=== DOCUMENT ") else blk
        did = blk.split("|")[0].replace("=== DOCUMENT ", "").strip()
        norm = re.sub(r"\s+", " ", full)
        docs_map[did] = {"raw": full, "norm": norm, "norm_lower": norm.lower(), "meta": {"sha256": "", "source_url": ""}}
        docs_list.append({"id": did, "text": full, "tokens": len(full) // 4})
    return txt, docs_map, docs_list


def build_task_prompt(cases: list[dict]) -> str:
    lines = [
        "You are auditing contemporaneous Post Office Limited (POL) and Fujitsu Services (FUJ) operational, "
        "PEAK incident, Known Error Log (KEL), and reconciliation records.\n"
        f"You MUST output EXACTLY {len(cases)} typed evidence certificates in `certificates`, one for EVERY case_id listed below.\n"
        "For each case, reconstruct whether the reported operational conclusion or accounting "
        "discrepancy is independently supported by the supplied contemporaneous evidence.\n"
        "Distinguish: documented control, runtime operation, defect existence, potential impact, actual impact, "
        "individual causation, and insufficient corpus evidence. Only cite exact document IDs and verbatim quotes.\n\nCASES:"
    ]
    for c in cases:
        lines.append(
            f"- {c['case_id']} | Entity: {c['entity_scope']} | Scope: {c['software_version_scope']} "
            f"| Period: {c['time_interval']}\n  Claim: {c['claim_under_investigation']}"
        )
    return "\n".join(lines)


def run_heldout():
    gt = json.loads(HELDOUT_GT_PATH.read_text(encoding="utf-8"))
    cases = gt["cases"]
    task = build_task_prompt(cases)
    txt, docs_map, docs_list = load_docs_from_file(BENCH / "corpus_heldout.txt")
    key = transport.getkey()

    # 1. Full-Context Stage A -> Stage B -> Stage C/D
    p_a = f"{task}\n\n--- HELD-OUT CONTEMPORANEOUS CORPUS ({len(docs_list)} docs) ---\n{txt}"
    r_a = transport.invoke("heldout_A_fullctx", p_a, OUTPUT_PROPS, key, limit=48000, hard=900)
    a_certs = json.loads(r_a["output"])["certificates"]
    r_cd = run_stage_cd_review("heldout_ABCD_fullctx", a_certs, docs_map, full_context_text=None)
    sc_full = score_adjudicated("Heldout_FullCtx_ABCD", r_cd["adjudicated_certificates"], cases)

    # 2. Adaptive Retrieval (top-4 BM25 per case) -> Stage B -> Stage C/D
    pool_ids = set()
    for c in cases:
        for d in _bm25_rank(docs_list, [c["entity_scope"], c["time_interval"], c["claim_under_investigation"]], top_k=4):
            pool_ids.add(d["id"])
    ret_docs = [docs_map[i]["raw"] for i in sorted(pool_ids)]
    p_ret = f"{task}\n\n--- RETRIEVED CORPUS ({len(ret_docs)} docs) ---\n" + "\n\n".join(ret_docs)
    r_ret = transport.invoke("heldout_B_retrieval", p_ret, OUTPUT_PROPS, key, limit=48000, hard=660)
    b_certs = json.loads(r_ret["output"])["certificates"]
    r_ret_cd = run_stage_cd_review("heldout_E_retrieval_BCD", b_certs, docs_map, full_context_text=None)
    sc_ret = score_adjudicated("Heldout_Retrieval_BCD", r_ret_cd["adjudicated_certificates"], cases)

    out = {"heldout_fullctx_ABCD": sc_full, "heldout_retrieval_BCD": sc_ret}
    (RUNS / "heldout_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


def run_scaling():
    gt = json.loads((BENCH / "frozen_ground_truth_v2.json").read_text(encoding="utf-8"))
    cases = gt["cases"]
    task = build_task_prompt(cases)
    key = transport.getkey()
    results = []

    for label in ("500k", "1m", "2m", "3m"):
        txt, docs_map, docs_list = load_docs_from_file(BENCH / f"corpus_scale_{label}.txt")
        p = f"{task}\n\n--- SCALING CORPUS ({label}, {len(docs_list)} docs) ---\n{txt}"
        r = transport.invoke(f"scale_{label}_stageA", p, OUTPUT_PROPS, key, limit=48000, hard=900)
        if not r.get("output"):
            results.append({"scale": label, "status": r.get("status"), "usage": r.get("usage"), "elapsed_s": r.get("elapsed_s")})
            continue
        a_certs = json.loads(r["output"])["certificates"]
        r_cd = run_stage_cd_review(f"scale_{label}_ABCD", a_certs, docs_map, full_context_text=None)
        sc = score_adjudicated(f"Scale_{label}", r_cd["adjudicated_certificates"], cases)
        results.append({
            "scale": label,
            "docs": len(docs_list),
            "stageA_usage": r.get("usage"),
            "stageA_elapsed_s": r.get("elapsed_s"),
            "stageCD_usage": r_cd.get("usage"),
            "stageCD_elapsed_s": r_cd.get("elapsed_s"),
            **sc,
        })
    (RUNS / "scaling_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    if sys.argv[1] == "heldout":
        run_heldout()
    elif sys.argv[1] == "scaling":
        run_scaling()
