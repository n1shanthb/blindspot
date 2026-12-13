# Direct reasoning evaluation protocol

GridPulse and Horizon C1–C8 are development diagnostics. The previously queried H1–H8 are historical regression cases. Freeze a fresh, unseen evaluation before making prospective claims. Keep the existing artifacts and frozen labels as published. Record independent annotation decisions in a new reviewed dataset with exact wording, raw evidence offsets, opposing passages and required evidence chains.

| Order | Diagnostic | Comparison and stopping rule |
|---|---|---|
| 0 | Offline replay | Compare saved proposal, ledger alone, ledger with challenge, persisted status and mechanically checked proposal. Reverse challenge order. Account for timeouts separately. |
| 1 | GridPulse direct | One request over the 16 original evidence documents and eight verbatim questions. Compare against the saved 5/8 proposal and 2/8 final. Advance if judgments are defensible and target at least 7/8. If batching omits answers, isolate batching with one split comparison. |
| 2 | Horizon case-specific oracle | Eight requests using unchanged questions and each case's own original sources. Use neutral question IDs. Target 7/8, eight complete answers and zero invented decisive citations or unsupported individual causation. Stop before large-context work if Savant fails on clear cases. |
| 3 | Saved discovery packets | Reassess original source packets without re-submitting the archive. Compare with direct results. Skip the GridPulse arm if direct mode is selected for small collections. Drop at most one status match and preserve decisive opposing evidence. |
| 4 | Lightweight global discovery | Gate the GridPulse run before the 21-document Horizon union. Require complete question coverage, at least 95% decisive-span recall and preservation of material opposing evidence. Run packet assessments only if discovery passes. |
| 5 | Matched comparison | Start with a frozen 120K–250K collection. Compare full archive discovery, identifier-preserving BM25 with one reference expansion, and verified map evidence over document-aligned chunks. Use identical assessment prompts and window construction. Move to the full archive only after the smaller gates pass. |

Before a full archive comparison, register the criteria from the approved report. Target at least 7/8 development status matches and two additional complete evidence chains versus each baseline, or register a different meaningful effect in advance. Compare quotation integrity, causal overclaims, token usage and wall latency. Stop if less expensive arms recover equivalent evidence or if global discovery repeatedly omits decisive evidence. Report successful-only and end-to-end rates together.

Preserve the C1 compression-loss witness in `runs/c1_c6_c7_audit.json` and its original map and reduce artifacts. Include both POL00001313 and POL00028898, maintain distinct version and incident contexts, and distinguish technical attribution from independently established loss. The retrieval arm found both records and still missed the verdict, so compare document recall, decisive-span recall and reconciliation independently.

The diagnostic CLI defaults to a dry run. Estimate counts use the locally cached o200k vocabulary when available and UTF-8 bytes divided by three otherwise. Counts describe prompt input and exclude provider framing and schema accounting. Output allocations are request limits. Provider usage remains authoritative for completed requests. Gates that depend on annotated decisive spans require a separately frozen reference set before interpreting scores.

For the live backend the default is `legacy`. Select `direct` or `global_direct` explicitly using `BLINDSPOT_REASONING_MODE` after diagnostic review.
