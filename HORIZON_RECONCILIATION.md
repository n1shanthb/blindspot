# Horizon saved-evidence reconciliation replay

This two-arm diagnostic reuses the discovery associations from horizon-coverage-replay-32k. Only reconciliation changed. Savant 1.4 High received one request per arm with a 32,000 output cap and the same instructions. No discovery calls or retries. The frozen reference and protocol hashes matched at preflight.

The baseline counted 55 full-context links with eligible endpoints out of 57 attempts. Of these, 51 used QUALIFIES. Of 13 registered targets, six lacked an endpoint, six lacked the directed pair, and Q007 had the pair D031-P014 to D031-P015 labeled QUALIFIES instead of PROCEDURAL_DEPENDENCY. Retrieval used question IDs as destinations and lost all 130 links.

The replay scoped passage IDs by question, separated reconciliation from discovery and defined direction and type. Valid endpoints improved to 7/7 and 34/34. Full context emitted all seven links on the missing-evidence control, which has no registered links. Retrieval matched two directed pairs but called both FOLLOWED_BY instead of QUALIFIES (Q004 D309-P005 to D309-P010 and Q005 D091-P008 to D091-P009). No partial credit.

| Case | A anchors | B anchors | A links emitted | B links emitted | Registered links required |
|---|---:|---:|---:|---:|---:|
| Q001 | 2/3 | 1/3 | 0 | 3 | 2 |
| Q002 | 1/3 | 1/3 | 0 | 2 | 2 |
| Q003 | 1/3 | 2/3 | 0 | 3 | 2 |
| Q004 | 3/3 | 3/3 | 0 | 4 | 2 |
| Q005 | 2/3 | 2/3 | 0 | 3 | 2 |
| Q006 | 2/3 | 2/3 | 0 | 5 | 1 |
| Q007 | 3/3 | 0/3 | 0 | 6 | 2 |
| Q008 | 1/2 | 1/2 | 7 | 8 | 0 |

Both arms stayed at 0/13 exact directed typed matches and 0/8 complete chains. Every case lacks a required passage or a required link. Independent blind review of additional or unsupported relationships remains outstanding. No semantic precision claim follows from ID validity.

| Arm | Required documents | Decisive | Opposing | Input | Output | Reasoning included | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| A full context | 11/14 | 11/17 | 4/6 | 28479 | 8748 | 8126 | 79.281 |
| B adaptive retrieval | 10/14 | 9/17 | 3/6 | 25691 | 11267 | 8208 | 137.406 |

Times and tokens cover the two concurrent reconciliation requests only. Saved private artifacts are in diagnostic-results/horizon-typed-relations-v1. Run python benchmark/scripts/audit_reconciliation.py --typed and python benchmark/scripts/score_horizon_viability.py --typed locally with those artifacts. The review file records structural exclusions only.
