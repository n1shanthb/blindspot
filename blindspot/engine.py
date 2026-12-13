"""Blindspot investigation engine: Unified schema, Live Savant pipeline, Persistence, and Recorded Horizon mode."""
from __future__ import annotations
import datetime as dt
import json
import os
import re
import sys
import threading
import time
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import transport
from blindspot.recovery_pipeline import (
    CONTRACT_EXTRACTION_PROPS,
    build_claim_contract_from_dict,
    run_compiled_claim_pipeline,
)
from blindspot.direct_reasoning import (ReasoningConfig, prepare_questions,
                                        run_evidence_investigation)
from blindspot.ingest import assemble_global_context, ingest_documents
from pipeline_v2 import stage_b_verify

RUNS = BASE / "runs"
INV_DIR = RUNS / "investigations"
BENCH = BASE / "benchmark"
GT_V2_PATH = BENCH / "frozen_ground_truth_v2.json"

_JOBS_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}


def _build_executive_summary(certs: list[dict], doc_count: int, mode: str) -> str:
    if mode == "recorded":
        return (
            "Contemporaneous operational records document software-related accounting discrepancies "
            "across Legacy Horizon (2008) and Horizon Online (2010). Similar symptoms do not prove "
            "identical underlying code defects, and individual financial causation remains unverified across the closed corpus."
        )
    if not certs:
        return f"Processed {doc_count} operational record(s), but no verified evidence certificates were produced."
    counts: dict[str, int] = {}
    verified_spans = 0
    for c in certs:
        scd = c.get("stage_cd_review") or {}
        st = scd.get("derived_status") or c.get("final_epistemic_status") or "UNKNOWN"
        counts[st] = counts.get(st, 0) + 1
        quotes = scd.get("quotations_audit") or c.get("quotations_audit") or scd.get("verified_exact_quotes") or c.get("verified_exact_quotes") or []
        verified_spans += sum(1 for q in quotes if q.get("verified"))
    summary_parts = [f"{v} {k}" for k, v in sorted(counts.items())]
    return (
        f"Audited {doc_count} operational record(s) across {len(certs)} investigated claim(s) "
        f"({', '.join(summary_parts)}), grounded by {verified_spans} deterministically verified verbatim span(s)."
    )


def _persist_investigation(result: dict, doc_map: dict[str, dict]) -> None:
    INV_DIR.mkdir(parents=True, exist_ok=True)
    inv_id = result["id"]
    # Never persist API keys; ensure no secrets exist in metadata
    safe_result = {k: v for k, v in result.items() if "key" not in k.lower()}
    (INV_DIR / f"{inv_id}.json").write_text(json.dumps(safe_result, indent=2), encoding="utf-8")
    docs_payload = {
        did: {"id": did, "meta": rec["meta"], "raw": rec["raw"], "norm": rec["norm"]}
        for did, rec in doc_map.items()
    }
    (INV_DIR / f"{inv_id}_docs.json").write_text(json.dumps(docs_payload), encoding="utf-8")


def list_saved_investigations() -> list[dict]:
    if not INV_DIR.exists():
        return []
    out = []
    for p in sorted(INV_DIR.glob("live_*.json"), reverse=True):
        if p.name.endswith("_docs.json"):
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            cs = d.get("corpus_summary") or {}
            u = d.get("run_usage") or {}
            out.append({
                "id": d.get("id", p.stem),
                "title": d.get("title") or d.get("objective", "")[:60],
                "objective": d.get("objective", ""),
                "status": d.get("status", "completed"),
                "created_at": d.get("created_at", ""),
                "doc_count": cs.get("accepted_count", 0),
                "input_tokens": u.get("input_tokens") or cs.get("total_o200k_tokens", 0),
                "elapsed_s": d.get("elapsed_s", 0),
                "claim_count": len(d.get("certificates") or []),
            })
        except Exception:
            continue
    return out


def load_saved_investigation(inv_id: str) -> dict | None:
    if not inv_id or "/" in inv_id or "\\" in inv_id or ".." in inv_id:
        return None
    p = INV_DIR / f"{inv_id}.json"
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def load_saved_investigation_doc(inv_id: str, doc_id: str) -> dict | None:
    if not inv_id or "/" in inv_id or "\\" in inv_id or ".." in inv_id:
        return None
    p = INV_DIR / f"{inv_id}_docs.json"
    if not p.is_file():
        return None
    docs = json.loads(p.read_text(encoding="utf-8"))
    return docs.get(doc_id)


def run_live_investigation(
    raw_docs: list[dict],
    objective: str,
    api_key: str,
    title: str = "Live Operational Investigation",
    progress_cb=None,
    cancel_event: threading.Event | None = None,
    reasoning_mode: str | None = None,
) -> dict:
    """Run a real live investigation against Savant with user-provided API key."""
    started = time.monotonic()
    mode = reasoning_mode or os.environ.get("BLINDSPOT_REASONING_MODE", "legacy")
    if mode not in {"legacy", "direct", "global_direct"}:
        raise ValueError(f"Unknown live reasoning mode {mode}")
    inv_id = f"live_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    created_at = dt.datetime.now(dt.timezone.utc).isoformat()
    errors: list[str] = []

    def emit(stage: str, msg: str, usage: dict | None = None):
        if progress_cb:
            progress_cb(stage, msg, usage)

    emit("ingesting", f"Normalizing & deduplicating {len(raw_docs)} uploaded document(s)...")
    ingested = ingest_documents(raw_docs)
    for sk in ingested.get("skipped", []):
        errors.append(f"Skipped {sk['id']}: {sk['reason']}")

    if ingested["accepted_count"] == 0:
        res = {
            "id": inv_id,
            "mode": "live",
            "title": title or "Live Operational Investigation",
            "objective": objective,
            "status": "failed",
            "created_at": created_at,
            "model": "subq-savant-1.4",
            "error": "No valid readable text found in uploaded documents. " + ("; ".join(errors) if errors else ""),
            "errors": errors,
            "corpus_summary": {
                "accepted_count": 0,
                "duplicate_count": ingested["duplicate_count"],
                "skipped_count": ingested["skipped_count"],
                "total_o200k_tokens": 0,
                "documents_all": [],
            },
            "run_usage": None,
            "elapsed_s": 0,
            "stage_cd_usage": None,
            "stage_cd_elapsed_s": 0,
            "certificates": [],
            "executive_summary": "Investigation failed during ingestion: no readable records.",
        }
        _persist_investigation(res, {})
        return res

    if cancel_event and cancel_event.is_set():
        return {"id": inv_id, "mode": "live", "title": title, "objective": objective, "status": "cancelled", "created_at": created_at, "certificates": [], "errors": errors}

    context_text, included_meta, omitted_meta = assemble_global_context(ingested["documents"])
    if omitted_meta:
        errors.append(f"{len(omitted_meta)} document(s) exceeded the 2.4M-token context budget and were omitted: {[o['id'] for o in omitted_meta]}")

    doc_map = {}
    for d in ingested["documents"]:
        norm = re.sub(r"\s+", " ", f"=== DOCUMENT {d['id']} | TITLE: {d['title']} | YEARS: {','.join(d.get('years', []))} ===\n{d['text']}")
        doc_map[d["id"]] = {"raw": d["text"], "norm": norm, "norm_lower": norm.lower(), "meta": d}

    if mode != "legacy":
        eligible = {m["id"]: doc_map[m["id"]] for m in included_meta}
        limitations = [
            {"doc_id": m["id"], "limitation": m["reason"]} for m in omitted_meta
        ]
        result = run_evidence_investigation(
            prepare_questions(objective), context_text, eligible, api_key, inv_id,
            RUNS, ReasoningConfig(mode), emit, cancel_event, limitations=limitations,
        )
        result.update(
            id=inv_id, mode="live", title=title or "Live Operational Investigation",
            objective=objective, created_at=created_at, model="subq-savant-1.4",
            errors=errors, stage_cd_status=result["status"],
            run_usage=result["total_usage"], stage_cd_usage=None, stage_cd_elapsed_s=None,
            corpus_summary={
                **{key: ingested[key] for key in ("accepted_count", "duplicate_count",
                                                  "skipped_count", "total_o200k_tokens")},
                "omitted_count": len(omitted_meta), "documents_all": included_meta,
            },
            executive_summary=_build_executive_summary(
                result["certificates"], len(included_meta), "live"),
        )
        emit("persisting", "Saving evidence, conclusions and provenance.")
        result["wall_elapsed_s"] = result["elapsed_s"] = time.monotonic() - started
        _persist_investigation(result, doc_map)
        return result

    # Phase 2: Freeze immutable ClaimContracts from objective + document index before evidence discovery
    emit("ingesting", f"Freezing immutable ClaimContracts from objective ({len(included_meta)} indexed records)...")
    transport.OUTPUT = RUNS
    contract_prompt = (
        "You are Blindspot's Claim Contract Designer.\n"
        "Decompose the INVESTIGATIVE OBJECTIVE into distinct, testable, single-polarity ClaimContracts BEFORE evidence discovery.\n"
        "RULES:\n"
        "- Each contract must state a clear proposition (e.g. if the objective asks 'operator error vs firmware bug', frame the proposition as 'Operator error caused the discrepancy', with `polarity = negative_attribution` and `acceptable_counterevidence = firmware/software defect refuting operator-error-only attribution`).\n"
        "- Set `quantifiers` to `timestamp_event` for specific date/event checks, `full_period` for whole-period controls, or `existence` for record-presence checks.\n"
        "- List 2-3 specific `proof_obligations` per contract and mark irrelevant dimensions in `irrelevant_dimensions` (never include `evidence_sufficiency` in `irrelevant_dimensions`).\n\n"
        f"INVESTIGATIVE OBJECTIVE:\n{objective}\n\n"
        f"INDEXED RECORDS:\n{json.dumps([{'id': m['id'], 'title': m['title'], 'years': m.get('years', [])} for m in included_meta], indent=1)}"
    )
    c_res = transport.invoke(f"{inv_id}_contracts", contract_prompt, CONTRACT_EXTRACTION_PROPS, api_key, limit=12000, hard=180)
    contracts = []
    if c_res.get("output"):
        try:
            contracts = [build_claim_contract_from_dict(r) for r in json.loads(c_res["output"]).get("contracts", [])]
        except Exception as exc:
            errors.append(f"Contract extraction parse error: {exc}")

    if not contracts:
        contracts = [
            build_claim_contract_from_dict({
                "claim_id": "CLAIM_1",
                "proposition": objective,
                "subject_entity": title or "Operational Corpus",
                "predicate": "supported_by_evidence",
                "asserted_condition": objective,
                "time_scope": "As specified",
                "polarity": "affirmative",
                "quantifiers": "timestamp_event",
                "claim_type": "requirement_fulfillment",
                "applicable_requirements": objective,
                "proof_obligations": ["Verify whether contemporaneous evidence supports or refutes the claim."],
            })
        ]

    if cancel_event and cancel_event.is_set():
        return {"id": inv_id, "mode": "live", "title": title, "objective": objective, "status": "cancelled", "created_at": created_at, "certificates": [], "errors": errors}

    # Phases 3-6: Global Evidence Compilation -> Deterministic Span Verify -> Parallel Claim Reasoning -> Structured Challenges -> Adjudication
    pipe_out = run_compiled_claim_pipeline(
        contracts=contracts,
        context_text=context_text,
        doc_map=doc_map,
        api_key=api_key,
        run_label=inv_id,
        run_dir=RUNS,
        progress_cb=progress_cb,
    )

    if pipe_out.get("status") == "failed":
        final_res = {
            "id": inv_id,
            "mode": "live",
            "title": title or "Live Operational Investigation",
            "objective": objective,
            "status": "failed",
            "created_at": created_at,
            "model": "subq-savant-1.4",
            "error": pipe_out.get("error") or "Global compilation failed.",
            "errors": errors,
            "corpus_summary": {
                "accepted_count": ingested["accepted_count"],
                "duplicate_count": ingested["duplicate_count"],
                "skipped_count": ingested["skipped_count"],
                "omitted_count": len(omitted_meta),
                "total_o200k_tokens": ingested["total_o200k_tokens"],
                "documents_all": included_meta,
            },
            "run_usage": pipe_out.get("compile_usage"),
            "elapsed_s": pipe_out.get("compile_elapsed_s", 0),
            "stage_cd_usage": None,
            "stage_cd_elapsed_s": 0,
            "certificates": [],
            "executive_summary": f"Investigation failed: {pipe_out.get('error')}",
        }
        _persist_investigation(final_res, doc_map)
        return final_res

    merged_certs = pipe_out.get("certificates", [])
    cd_in = sum((c.get("assess_usage") or {}).get("input_tokens", 0) + (c.get("challenge_usage") or {}).get("input_tokens", 0) for c in merged_certs)
    cd_out = sum((c.get("assess_usage") or {}).get("output_tokens", 0) + (c.get("challenge_usage") or {}).get("output_tokens", 0) for c in merged_certs)
    cd_elapsed = round(sum((c.get("assess_elapsed_s") or 0) + (c.get("challenge_elapsed_s") or 0) for c in merged_certs), 3)
    stage_cd_usage = {"input_tokens": cd_in, "output_tokens": cd_out, "total_tokens": cd_in + cd_out}
    overall_status = "completed" if merged_certs and all(not c.get("error") for c in merged_certs) else "partial"

    emit("persisting", "Saving verified investigation & provenance...")
    final_res = {
        "id": inv_id,
        "mode": "live",
        "title": title or "Live Operational Investigation",
        "objective": objective,
        "status": overall_status,
        "created_at": created_at,
        "model": "subq-savant-1.4",
        "errors": errors,
        "corpus_summary": {
            "accepted_count": ingested["accepted_count"],
            "duplicate_count": ingested["duplicate_count"],
            "skipped_count": ingested["skipped_count"],
            "omitted_count": len(omitted_meta),
            "total_o200k_tokens": ingested["total_o200k_tokens"],
            "documents_all": included_meta,
        },
        "run_usage": pipe_out.get("compile_usage"),
        "elapsed_s": pipe_out.get("compile_elapsed_s", 0),
        "stage_cd_status": overall_status,
        "stage_cd_usage": stage_cd_usage,
        "stage_cd_elapsed_s": cd_elapsed,
        "evidence_graph": pipe_out.get("evidence_graph"),
        "certificates": merged_certs,
        "executive_summary": _build_executive_summary(merged_certs, ingested["accepted_count"], "live"),
    }
    _persist_investigation(final_res, doc_map)
    return final_res


def start_live_investigation_job(raw_docs: list[dict], objective: str, api_key: str, title: str = "Live Operational Investigation") -> dict:
    job_id = f"job_{uuid.uuid4().hex[:10]}"
    cancel_ev = threading.Event()
    t0 = time.monotonic()

    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "job_id": job_id,
            "stage": "queued",
            "events": ["Queued investigation job"],
            "elapsed_s": 0.0,
            "usage": None,
            "status": "running",
            "result": None,
            "cancel_event": cancel_ev,
        }

    def progress_cb(stage: str, msg: str, usage: dict | None = None):
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if not job:
                return
            job["stage"] = stage
            job["elapsed_s"] = round(time.monotonic() - t0, 2)
            if usage:
                job["usage"] = usage
            if not job["events"] or job["events"][-1] != msg:
                job["events"].append(msg)

    def _worker():
        try:
            res = run_live_investigation(raw_docs, objective, api_key, title=title, progress_cb=progress_cb, cancel_event=cancel_ev)
            with _JOBS_LOCK:
                job = _JOBS[job_id]
                job["elapsed_s"] = round(time.monotonic() - t0, 2)
                job["stage"] = res.get("status", "completed")
                job["status"] = res.get("status", "completed")
                job["usage"] = res.get("run_usage") or job["usage"]
                job["result"] = res
                job["events"].append(f"Finished with status: {job['status']}")
        except Exception as exc:
            with _JOBS_LOCK:
                job = _JOBS[job_id]
                job["elapsed_s"] = round(time.monotonic() - t0, 2)
                job["stage"] = "failed"
                job["status"] = "failed"
                job["result"] = {"status": "failed", "error": str(exc)}
                job["events"].append(f"Error: {exc}")

    th = threading.Thread(target=_worker, daemon=True)
    th.start()
    return {"job_id": job_id}


def get_job_status(job_id: str) -> dict | None:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return None
        return {k: v for k, v in job.items() if k != "cancel_event"}


def cancel_live_job(job_id: str) -> bool:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return False
        job["cancel_event"].set()
        job["events"].append("Cancellation requested by user")
        return True


def load_recorded_investigation() -> dict:
    """Load the actual saved Horizon experimental results in the unified schema (no fabrication)."""
    manifest = json.loads((BENCH / "corpus_manifest.json").read_text(encoding="utf-8"))
    gt_v2 = json.loads(GT_V2_PATH.read_text(encoding="utf-8"))
    arm_a_raw = json.loads((RUNS / "arm_A_full_context.json").read_text(encoding="utf-8"))
    arm_a_certs = json.loads(arm_a_raw["output"])["certificates"]
    v2_rescore = json.loads((RUNS / "v2_rescore.json").read_text(encoding="utf-8"))
    c1_audit = json.loads((RUNS / "c1_c6_c7_audit.json").read_text(encoding="utf-8"))
    v1_comp = json.loads((RUNS / "final_comparison.json").read_text(encoding="utf-8"))

    adv_by_case = {}
    adv_usage = None
    adv_elapsed = None
    adv_path = RUNS / "ablation_C_fullctx_plus_compact_CD.json"
    if adv_path.exists():
        adv_raw = json.loads(adv_path.read_text(encoding="utf-8"))
        adv_usage = adv_raw.get("usage")
        adv_elapsed = adv_raw.get("elapsed_s")
        for ac in adv_raw.get("adjudicated_certificates", []):
            adv_by_case[ac["case_id"]] = ac

    a_v2 = next(r for r in v2_rescore if r["arm"] == "A_full_context")
    audit_by_case = {p["case_id"]: p for p in a_v2["per_case"]}
    gt_by_case = {c["case_id"]: c for c in gt_v2["cases"]}

    merged_certs = []
    for c in arm_a_certs:
        cid = c["case_id"]
        merged_certs.append({
            **c,
            "v2_ground_truth": gt_by_case.get(cid, {}),
            "v2_audit": audit_by_case.get(cid, {}),
            "stage_cd_review": adv_by_case.get(cid),
        })

    heldout = json.loads((RUNS / "heldout_results.json").read_text(encoding="utf-8")) if (RUNS / "heldout_results.json").exists() else None
    scaling = json.loads((RUNS / "scaling_results.json").read_text(encoding="utf-8")) if (RUNS / "scaling_results.json").exists() else None

    return {
        "id": "horizon_recorded",
        "mode": "recorded",
        "title": "Post Office Horizon Inquiry — Recorded Research Case",
        "objective": "Reconstruct whether reported Horizon branch accounting discrepancies and operational conclusions are supported by contemporaneous pre-2016 technical and operational evidence.",
        "status": "completed",
        "corpus_summary": {
            "total_kept_pool": manifest["total_kept_pool"],
            "total_kept_pool_tokens": manifest["total_kept_pool_tokens"],
            "rejected_stats": manifest["rejected_stats"],
            "frozen_doc_count": manifest["frozen_doc_count"],
            "frozen_fuj_count": manifest["frozen_fuj_count"],
            "frozen_pol_count": manifest["frozen_pol_count"],
            "frozen_o200k_tokens": manifest["frozen_o200k_tokens"],
            "accepted_count": manifest["frozen_doc_count"],
            "total_o200k_tokens": manifest["frozen_o200k_tokens"],
            "documents_all": manifest["documents"],
            "documents_sample": manifest["documents"][:120],
        },
        "run_usage": arm_a_raw.get("usage"),
        "elapsed_s": arm_a_raw.get("elapsed_s"),
        "stage_cd_usage": adv_usage,
        "stage_cd_elapsed_s": adv_elapsed,
        "model": arm_a_raw.get("model"),
        "certificates": merged_certs,
        "executive_summary": _build_executive_summary(merged_certs, manifest["frozen_doc_count"], "recorded"),
        "c1_flagship_audit": c1_audit,
        "v1_benchmark": v1_comp["summary"],
        "v2_benchmark": [{k: v for k, v in r.items() if k != "per_case"} for r in v2_rescore],
        "v2_per_case_matrix": [
            {
                "arm": r["arm"],
                "cases": {
                    p["case_id"]: {
                        "expected": p["expected_v2_status"],
                        "predicted": p["predicted_status"],
                        "ok": p["derived_status_ok"],
                        "overclaim": p["causation_overclaim"],
                    }
                    for p in r["per_case"]
                },
            }
            for r in v2_rescore
        ],
        "heldout_results": heldout,
        "scaling_results": scaling,
    }
