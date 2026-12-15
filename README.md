# Blindspot

**A long-context evidence discovery and human-review investigation platform.**

When an investigation spans millions of tokens across hundreds of technical and operational records, search-based retrieval can miss a single specification that qualifies the rest of the archive—and chunked summaries can drop exact figures and instructions before review.

Blindspot puts **434 authentic operational records** spanning **2.2 million corpus tokens** (`o200k_base`) into a **2.66 million provider-reported discovery input-token** SubQ Savant request, verifies every cited passage against its original source hash and character offsets, and surfaces the primary evidence for human review.

- **3/3 vs. 0/3** required passages recovered on the financial-integrity question (`Q007`, exhibit `FUJ00001967`)
- **15/23 vs. 12/23** overall required passage recovery across eight evaluation questions
- **138/138** full-context source references resolved to original text

[Interactive Product Preview](https://blindspotgate.vercel.app) · [Watch the film](#demo-film) · [Run locally](#run-the-recorded-demo) · [Discovery benchmark](#evidence-discovery-benchmark) · [Research Archive](docs/RESEARCH_ARCHIVE.md)

![Blindspot Data Journal showing a timeline of 434 records and the two highlighted exhibits from 2008 and 2010](assets/screenshots/overview_1280x800.png)

## Demo film

[![Watch the Blindspot 1080p product film](assets/thumbnail.png)](https://github.com/n1shanthb/blindspot/releases/download/v1.0.0/blindspot-final-1080p.mp4)

Watch the [110-second 1080p product demonstration (MP4)](https://github.com/n1shanthb/blindspot/releases/download/v1.0.0/blindspot-final-1080p.mp4) via the public `v1.0.0` release.

## Interactive Product Preview vs. Local Implementation

- **Hosted Preview ([blindspotgate.vercel.app](https://blindspotgate.vercel.app)):** Interactive Product Preview serving the recorded Horizon investigation, financial-integrity and cross-release walkthroughs, and saved benchmark comparisons with zero setup. Full archival source-text inspection (`/api/doc`) and live Savant inference are omitted from the hosted serverless bundle.
- **Complete Local Implementation:** Run `python blindspot/server.py 8765` locally (with `python benchmark/scripts/setup_reader.py` for all 434 verified exhibits) to inspect full source documents and run live investigations with your own SubQ API key.

## What retrieval missed on the financial-integrity question

**Does a transaction correction delivery log establish financial integrity?** On this question (case `Q007`), exhibit `FUJ00001967` describes three details a reviewer needs to keep together:

- **Delivery (`D031-P014`):** A daily corrections file arrives from POLFS, and a log records how many corrections loaded into TPS.
- **Escalation (`D031-P015`):** If a correction cannot reach a branch, the support unit must raise a BIM exception report under the Day J service target.
- **Verification limit (`D031-P012`):** The specification warns against using the POLMIS stream to verify financial integrity because there is no formal reconciliation with POLFS.

The first two passages describe how corrections move through the system. The third explains why a reviewer needs separate evidence to verify the accounts. Adaptive retrieval’s 54-record selection missed `FUJ00001967` (`0/3`), whereas full-context Savant recovered all three (`3/3`).

## Two discrepancies across two software releases

Could branch error alone explain two accounting discrepancies recorded two years apart? The **cross-release guided walkthrough** (case `C1`) follows two support records through the archive:

| When | Original exhibit | What the record adds |
|---|---|---|
| February 2008 | `POL00001313` · Legacy Horizon T80 | Records a **+186.73** discrepancy, points to a known software problem (`PC0153498`), and classifies the defect as a code issue. |
| September 2010 | `POL00028898` · Horizon Online HNG-X 01.00 | Records **23.97**, describes an office rollover problem (`wrightm33145J`), and calls for a correction to branch accounts. |

Together, the records challenge an explanation based solely on user error while leaving open whether the two releases shared a code defect or what caused any individual's financial loss.

**Why the full archive mattered here.** In the [original comparison](BENCHMARK_REPORT.md), the first map-reduce pipeline omitted both amounts and the correction instruction from its intermediate summaries. Savant saw both exhibits in a single **2,262,977-input-token** request and cited them together. The [saved C1 audit](runs/c1_c6_c7_audit.json) preserves what survived each approach.

## Run the recorded demo

From the repository root, use Python 3.11 or newer. The recorded investigation uses saved results and requires no API key.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python benchmark/scripts/setup_reader.py
python blindspot/server.py 8765
```

In PowerShell, replace the activation line with `.\.venv\Scripts\Activate.ps1`.

The setup command downloads the pinned public archive once (~149 MB) and verifies all 434 exhibits. Skip that command for the lightweight recorded walkthrough without full document text.

Open [localhost:8765](http://127.0.0.1:8765). From **Overview**, select **Launch Q007 guided walkthrough** to step through the three recovered `FUJ00001967` passages alongside the saved adaptive retrieval miss, then click **Inspect FUJ00001967** (or search for `financial integrity` and `Day J` in **Documents**). For the cross-release case, select **Launch C1 guided walkthrough**, then open **Benchmark** for the **15/23 vs 12/23** discovery comparison or **Report** to export findings.

## Evidence discovery benchmark

Both arms used Savant High, the same eight questions, the same discovery instructions, and the same passage verification rules. Full context received all 434 records; adaptive retrieval selected 54 records using search and reference expansion.

| Measure | Full context | Adaptive retrieval |
|---|---:|---:|
| Required passages recovered | **15/23 (65.2%)** | 12/23 (52.2%) |
| Decisive passages | **11/17** | 9/17 |
| Opposing passages | **4/6** | 3/6 |
| Required question–document pairs | **11/14** | 10/14 |
| Questions with every required passage | **2/8** | 1/8 |
| Returned references resolving to source text | **138/138** | 128/129 |
| Discovery input tokens, provider-reported | 2,655,748 | 610,081 |

### Research Scope

Blindspot supports evidence discovery and human-led interpretation; it does not replace human judgment or establish automated causal verdicts. Key evaluation boundaries documented in [HORIZON_RECONCILIATION.md](HORIZON_RECONCILIATION.md) and [docs/RESEARCH_ARCHIVE.md](docs/RESEARCH_ARCHIVE.md):

- **Development-case reuse & frozen targets:** These eight cases were reused during development to refine discovery instructions and passage validation while scoring targets stayed frozen; they are not fresh held-out validation.
- **Token cost & recall concentration:** Full context used **4.35×** the discovery input tokens (`2,655,748` vs. `610,081`), and the financial-integrity question (`Q007`) accounts for the entire net passage gain (`3/3` vs. `0/3`; across the other seven questions, each arm recovered 12 passages with different misses).
- **Automated relationship chaining:** In the [reconciliation replay](HORIZON_RECONCILIATION.md), both arms matched **0/13** registered directed typed relationships and completed **0/8** evidence chains under the frozen rules.
- **Discovery benchmark vs. live pipeline:** The passage-discovery comparison above is a separate saved evaluation run; live investigations execute the application's Stage A–D pipeline (`blindspot/engine.py`).

## How to audit a finding

1. **Check the archive.** The [frozen manifest](benchmark/corpus_manifest.json) lists 217 Fujitsu and 217 Post Office records, their source URLs, and SHA-256 hashes (`2,203,147` tokens measured with `o200k_base`; provider counts also reflect request formatting, instructions, and passage labels).
2. **Check what the model could see.** The [corpus builder](benchmark/scripts/build_corpus.py) screens titles, dates, retrospective material, and duplicates. The 2019 Horizon Issues judgment (`RLIT0000007`) was held out for historical comparison.
3. **Check the citation.** In the discovery experiment, Savant returns passage IDs. The [resolver](benchmark/scripts/passage_resolution.py) checks document membership, [reconcile_saved.py](benchmark/scripts/reconcile_saved.py) checks source hashes and offsets, and [score_horizon_viability.py](benchmark/scripts/score_horizon_viability.py) requires full reference span coverage.
4. **Check the interpretation.** A valid citation establishes source provenance, not factual sufficiency or legal causation. Reviewers still determine whether a passage supports the claim and whether period and software version match.

Run the passage and reconciliation tests locally without calling Savant:

```bash
python -m unittest -v tests/test_passage_resolution.py tests/test_reconcile_saved.py
```

## Investigate your own records

Select **+ New investigation**, supply a SubQ API key, and upload records you have permission to send to the provider. Sample synthetic cases are provided in [AquaVault](examples/aquavault/) and [AeroCargo](examples/aerocargo/) (exclude `frozen_expected_outcomes.json` when testing blind).

Text, Markdown, reStructuredText, CSV, JSON, and log files are supported. For PDF and Word documents, install the optional readers:

```bash
python -m pip install pypdf python-docx
```

## Source archive setup

Run `python benchmark/scripts/setup_reader.py` from the repository root. It uses the [pinned public archive](https://github.com/dracos/pohi-evidence/tree/a3b94ffdb562315daef5207ffc564f23e0f0215e), restores records in manifest order, and verifies the complete text against the frozen SHA-256 hash.

| Optional environment variable | Default | Purpose |
|---|---|---|
| `BLINDSPOT_ARCHIVE` | `downloads/pohi-evidence.tar.gz` | Use a local archive or choose where to cache the download. |
| `BLINDSPOT_CORPUS_DIR` | `benchmark/` | Set the directory for `corpus_frozen.txt` in both setup and the reader. |
| `BLINDSPOT_BUILD_DIR` | `benchmark/rebuild/` | Keep the optional `python benchmark/scripts/build_corpus.py` screening run separate from the frozen manifest. |

## License & attribution

- **Software license:** Original Blindspot code is licensed under the [MIT License](LICENSE).
- **Third-party attribution:** Public Horizon Inquiry exhibits are sourced from [dracos/pohi-evidence](https://github.com/dracos/pohi-evidence/tree/a3b94ffdb562315daef5207ffc564f23e0f0215e) (`a3b94ffdb562315daef5207ffc564f23e0f0215e`); see [NOTICE](NOTICE) for third-party data and model notices.
- **Research archive:** See [docs/RESEARCH_ARCHIVE.md](docs/RESEARCH_ARCHIVE.md) for all preserved discovery, reconciliation, and evaluation artifacts.
