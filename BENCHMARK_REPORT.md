# Blindspot Benchmark Report (v1 & v2)

## 1. Corpus & Leakage Control
- **Frozen Corpus (`corpus_manifest.json`):** `434` pre-2016 contemporaneous records (`217` `FUJ` + `217` `POL`), `2,203,147` `o200k_base` tokens.
- **Exclusions:** `10,462` by title, `393` by post-2015 date, `165` undated, `155` by content-level screening (`EWHC`, `Fraser`, `Bates`, `Second Sight`, `Clarke`, `RLIT000`, `POL0002284`, `POL0011297`, `POL0046059`).
- **No-Context Control (`Arm F`):** `1/8` v1 (`3/8` v2, all `INSUFFICIENT_CORPUS` abstentions), `0` citations.

## 2. v1 Benchmark Summary (Frozen Prior to v2 Audit)
- **Arm A (Full-Context Savant):** `2,262,977` input tokens, `23,330` output tokens, `357.52s`, `4/8` exact status, `3/5` positive finding recall (`C1`, `C2`, `C3`), `53/53` valid citations, `40/53` verbatim quotes.
- **Arm B (Adaptive Retrieval):** `507,492` input tokens (2 calls), `22,480` output tokens, `350.09s`, `2/8` exact status, `1/5` positive finding recall, `1` false contradiction (`C7`).
- **Arm C (Map-Reduce v1):** `2,299,687` input tokens (13 calls), `117,493` output tokens, `2,198.01s`, `3/8` exact status, `2/5` positive finding recall (missed `C1`).
- **Arm E (Oracle, 17 docs):** `119,096` input tokens, `19,755` output tokens, `383.03s`, `3/8` exact status, `4/5` positive recall.

## 3. v2 Epistemic Rescore & Stronger Map-Reduce (`C2`)
Under `frozen_ground_truth_v2.json` (7 explicit dimensions; `C6`/`C7` revised to `CONTROL_DOCUMENTED=SUPPORTED, CONTROL_OPERATION_VERIFIED=UNKNOWN, derived=INSUFFICIENT_CORPUS`; `individual_causation_established=UNKNOWN` across all cases):

| Arm | Calls | Input Tokens | Output (Reasoning) Tokens | Cum. Latency (s) | v2 Derived Status | v2 Dimensions | False Contradictions | Causation Overclaims | Verified Exact Spans |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A: Full-Context** | 1 | 2,262,977 | 23,330 (17,130) | 357.52 | 4/8 | 29/44 | 2 | 3 | 43/53 |
| **B: Adaptive Retrieval** | 2 | 507,492 | 22,480 (15,711) | 350.09 | 3/8 | 30/44 | 1 | 1 | 39/51 |
| **C: Map-Reduce v1** | 13 | 2,299,687 | 117,493 (88,668) | 2,198.01 | 5/8 | 31/44 | 0 | 2 | 40/49 |
| **C2: Strong Map-Reduce** | 13 | 2,737,103 | 185,598 (137,559) | 2,864.33 | 3/8 | 28/44 | 0 | 0 | 49/53 |
| **D_blind: Deterministic** | 0 | 0 | 0 (0) | <1.0 | 4/8 | 26/44 | 0 | 0 | 24/24 |
| **E: Oracle (17 docs)** | 1 | 119,096 | 19,755 (14,695) | 383.03 | 5/8 | 28/44 | 0 | 3 | 54/57 |
| **F: No-Context** | 1 | 1,190 | 3,037 (546) | 26.17 | 3/8 | 23/44 | 0 | 0 | 0/0 |

## 4. Key Takeaways & Remaining Limitations
- **Why Full-Context Savant Matters:** Arm A is the only non-oracle arm to resolve all 3 `CONTRADICTED` cases (`C1`, `C2`, `C3`), using **8.0x fewer output tokens** and **8.0x less cumulative latency** than Strong Map-Reduce (`C2`).
- **Remaining Limitations:** (1) Under strict v2 epistemic rules, `Arm A` over-flagged `C6`/`C7` as `UNRESOLVED` (`2` false contradictions) and marked `individual_causation_proven: true` on `C1..C3` (`3` overclaims). (2) A second independent held-out case batch was not run to conserve remaining contest time before Dec 16; existing 8-case repeatability across 7 arms is preserved with full raw outputs.
