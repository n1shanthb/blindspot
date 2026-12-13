# Blindspot — Closed-Corpus Evidence Integrity Engine

Blindspot is an evidence integrity and reconciliation engine powered by **Savant (`subq-savant-1.4`)**. Given a large, heterogeneous collection of operational records, it reconstructs whether reported operational conclusions and accounting discrepancies are independently supported, contradicted, unresolved, or lack sufficient corpus evidence—using typed evidence certificates and deterministic verbatim-span verification.

## Architecture

```mermaid
flowchart LR
  A["Operational Records (.txt/.rst/.md)"] --> B["Ingest & Leakage/Dedup (ingest.py)"]
  B --> C["Global Context Assembly (2.20M o200k tokens)"]
  C --> D["Savant Streaming Inference (transport.py)"]
  D --> E["Typed Evidence Certificates (7 Dimensions)"]
  E --> F["Deterministic Verifier (verifier_v2.py: SHA-256, Offsets, Quotes)"]
  F --> G["Forensic Investigation Workspace (blindspot/ui/index.html)"]
```

## Corpus & Leakage-Screening Methodology

- **Source Archive:** `dracos/pohi-evidence` (UK Post Office Horizon IT Inquiry public exhibits, plain UTF-8 text).
- **Screening ([build_corpus.py](build_corpus.py)):**
  - Excluded `10,462` documents by title (witness statements, court judgments, inquiry responses, counsel advice, retrospective summaries, agreements).
  - Excluded `393` documents by post-2015 date or litigation/copyright date markers; `165` lacking pre-2016 dates.
  - Excluded `155` documents by full-text content screening (`EWHC`, `Justice Fraser`, `Bates & Ors`, `Second Sight`, `Clarke Advice`, `RLIT000`, `POL0002284`, `POL0011297`, `POL0046059`).
  - Applied SHA-256 and prefix/mid-body near-duplicate detection.
- **Frozen Corpus ([corpus_manifest.json](benchmark/corpus_manifest.json)):** `434` contemporaneous records (`217` `FUJ` + `217` `POL`, `2,203,147` `o200k_base` tokens).
- **Held-Out Evaluation Reference:** `RLIT0000007` (*Bates & Ors v Post Office Ltd (No 6) [2019] EWHC 3408 (QB)*), excluded from all model-visible inputs.

## Reproduction & Quick-Start for Judges

1. **Instant Recorded Demo (no API key required):**
   ```powershell
   python blindspot/server.py 8765
   ```
   Open `http://127.0.0.1:8765` to explore the 434-record Horizon Evidence Landscape, Flagship `C1` Walkthrough, Archival Reader, and Benchmark Lab.
2. **Live Investigation (BYO SubQ API Key):**
   - Click `+ New investigation` in the top bar.
   - Upload your own `.txt`, `.md`, `.rst`, `.csv`, `.json`, `.log`, `.pdf`, or `.docx` files—or upload the included sample operational audit corpora (`test_corpus_aquavault/` or `test_corpus_aerocargo/`, excluding `frozen_expected_outcomes.json`).
   - Enter your private `SUBQ_API_KEY` (kept in browser memory only; never persisted or logged).
3. **Offline Regression & Unit Tests:**
   ```powershell
   python -m unittest test_blindspot.py test_generic_adjudicator.py -v
   ```
4. **Full Horizon Corpus Reproduction (optional):**
   - Download `dracos/pohi-evidence` into `downloads/pohi-evidence.tar.gz` and run `python build_corpus.py`.
   - Run deterministic verification & v2 rescore: `python verifier_v2.py`.

## Limitations & Ethical-Use Documentation

- **Retrospective Research Demonstration:** Evaluated against held-out public judicial findings; Blindspot does not claim to discover new historical facts, overturn convictions, or adjudicate individual guilt or financial causation.
- **Absence vs. Non-Occurrence:** `INSUFFICIENT_CORPUS` denotes that the supplied closed packet lacks records to prove or refute a claim—never that an unrecorded event did not occur.
- **Citation vs. Entailment:** Deterministic verification proves `doc_id` existence and verbatim span offsets; semantic entailment is evaluated separately.
- **Redistribution:** Original inquiry exhibits are referenced via manifest hashes and `source_url` links; download `dracos/pohi-evidence` from its upstream repository rather than bundling raw exhibits.
