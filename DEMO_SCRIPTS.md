# Blindspot — Demonstration Scripts

## 30-Second X Submission Video Script
- **0:00–0:07:** Show the 434-document, 2.20M-token pre-2016 Post Office & Fujitsu operational packet (`POL00001313` in 2008 Legacy Horizon `T80` and `POL00028898` in 2010 Horizon Online `HNG-X 01.00`).
- **0:07–0:15:** Show why Map-Reduce failed `C1`: chunk compression dropped `+186.73`, `23.97`, and `"the branch accounts will need to be corrected"`, while chunk-level `NONE` absence statements caused the reducer to output `INSUFFICIENT_CORPUS`.
- **0:15–0:24:** Show Full-Context Savant (`2,262,977` provider input tokens in 1 pass, `357.5s`) resolving `C1` as `CONTRADICTED` with highlighted verbatim spans verified by SHA-256 + character offset, while keeping `individual_causation_established = UNKNOWN`.
- **0:24–0:30:** Show held-out `RLIT0000007` reference confirming the 2010 Receipts & Payments Mis-match bug. *"Blindspot: global evidence reconciliation over 2.26M tokens."*

## 3-Minute Walkthrough Script
1. **0:00–0:40 (Problem & Leakage Control):** Explain reported completion vs. independently supported completion, pre-2016 date filtering, and content-level leakage screening (`10,462` title + `393` date + `155` content exclusions).
2. **0:40–1:30 (Flagship `C1` Walkthrough):** Walk through `POL00001313` (`T80`, `+186.73`, `PC0153498`) and `POL00028898` (`HNG-X 01.00`, `23.97`, `PC0204765`, `KEL wrightm33145J`), clicking the verified quotes in the Source Document Viewer to show highlighted spans and SHA-256 hashes.
3. **1:30–2:15 (Epistemic Rigor v2):** Contrast `C1` (`CONTRADICTED` on user-error-only claim, `UNKNOWN` on independent financial causation and same-code-defect identity) with `C6`/`C7` (`CONTROL_DOCUMENTED=SUPPORTED`, `CONTROL_OPERATION_VERIFIED=UNKNOWN`) and `C8` (`INSUFFICIENT_CORPUS`).
4. **2:15–3:00 (Benchmark & Live Mode):** Show the v1 & v2 comparison tables (`Arm A` vs `Arm B` Retrieval vs `Arm C`/`C2` Map-Reduce vs `Arm D_blind` vs `Arm E` Oracle vs `Arm F` No-Context), then switch to the Live Investigation tab to demonstrate arbitrary operational record ingestion.
