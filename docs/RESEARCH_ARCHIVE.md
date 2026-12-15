# Blindspot Research & Benchmark Archive

This document indexes the preserved research scripts, frozen targets, and historical results (including negative and incomplete findings) retained in the repository for independent verification.

## 1. Evidence Discovery & Reconciliation Replay (Latest)

- **Summary report:** [HORIZON_RECONCILIATION.md](../HORIZON_RECONCILIATION.md)
- **Frozen passage targets & protocol:**
  - [diagnostic-results/horizon-viability-reference-v1.json](../diagnostic-results/horizon-viability-reference-v1.json)
  - [diagnostic-results/horizon-viability-protocol-v1.md](../diagnostic-results/horizon-viability-protocol-v1.md)
  - [diagnostic-results/horizon-viability-reference-review-v1.md](../diagnostic-results/horizon-viability-reference-review-v1.md)
  - [diagnostic-results/horizon-viability-budget-gate-v1.json](../diagnostic-results/horizon-viability-budget-gate-v1.json)
- **Saved runs:**
  - `diagnostic-results/horizon-coverage-replay-32k/` — 15/23 (65.2%) Full Context vs 12/23 (52.2%) Adaptive Retrieval; 138/138 vs 128/129 resolved references; Q007 `FUJ00001967` 3/3 vs 0/3.
  - `diagnostic-results/horizon-typed-relations-v1/` — Typed relationship reconciliation replay (`0/13` registered links matched, `0/8` complete chains across both arms).
  - `diagnostic-results/horizon-viability-run-v1/`, `horizon-recovery-high-v1/`, `horizon-coverage-replay-v1/` — Earlier discovery and budget-gate runs preserved for auditability.
- **Verification & scoring scripts:**
  - `benchmark/scripts/passage_resolution.py` / `tests/test_passage_resolution.py`
  - `benchmark/scripts/reconcile_saved.py` / `tests/test_reconcile_saved.py`
  - `benchmark/scripts/audit_reconciliation.py` (`python benchmark/scripts/audit_reconciliation.py --typed`)
  - `benchmark/scripts/score_horizon_viability.py` (`python benchmark/scripts/score_horizon_viability.py --typed`)
  - `benchmark/scripts/run_horizon_viability.py`

## 2. Research and Evaluation Archive (Epistemic & Reasoning Benchmarks)

- **Summary report:** [BENCHMARK_REPORT.md](../BENCHMARK_REPORT.md)
- **Saved artifacts (`runs/`):**
  - `runs/c1_c6_c7_audit.json` — Audited C1 cross-release compression-loss trace (`POL00001313` + `POL00028898`).
  - `runs/final_comparison.json` & `runs/v2_rescore.json` — Original v1/v2 epistemic rescore across Arms A–F.
  - `runs/heldout_results.json` — 8-case held-out benchmark (2.10M tokens): Full-Context tied Retrieval on exact status (3/8) and trailed on dimensions (41.3% vs 52.2%).
  - `runs/scaling_results.json` — 500K–3.09M nested context scaling results.
- **Reproducibility scripts:** `evaluate_all.py`, `run_arms.py`, `run_c2_and_dblind.py`, `build_heldout_and_scaling.py`, `run_heldout_and_scaling.py`, `audit_c1.py`, `replay_reasoning.py`, `run_reasoning_diagnostics.py`, `score_reasoning.py`.
