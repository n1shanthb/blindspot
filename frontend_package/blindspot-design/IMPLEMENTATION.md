# Antigravity implementation brief — Data Journal

## Non-negotiable
Use the selected 07 Data Journal board and supplied reference frontend as the visual source of truth. Do not reinterpret into dark SaaS cards, cyan dashboards, gradients, generic hero art or icon-heavy panels. Preserve the existing Blindspot backend, Savant reasoning pipeline, all raw runs, evidence verification and pending validation. Action Atlas remains untouched. Work on a separate frontend branch. No public deployment without approval.

## Visual system
Warm paper #FDFAF6, ink #17283B, editorial orange #C94D16, muted blue #477E9D, fine rules #D9DFE1. White only for source sheets and focused surfaces. Georgia or properly licensed Fraunces for editorial headings; Inter or system sans for body. No font files supplied. Headings 48–72 desktop hero, 32 section, 24 subsection; body 15–16 with 1.65 line height; metadata 11–12. Use a consistent 8px spacing rhythm, 48–80px section gaps, 4–6px radii, mostly flat surfaces and 1px dividing rules. Maximum content width 1440px; generous margins. Orange communicates focus, not generic success; semantic states use words plus color. Avoid pill overload. Use SVG assets sparingly; contours are decorative, not scientific data.

## Screens
1. Overview: quiet wordmark/navigation, editorial title, plain-language research context, three compact facts, timeline, clear entry into recorded case or new investigation. Do not lead with benchmark stats.
2. Workspace: 220px case index, flexible evidence narrative/graph, 280px inspector. Readable case titles first; identifiers as metadata. Select findings and navigate to sources, preserve active case and back navigation. Graph edges must distinguish documented relation from hypothesis; no unsupported causal link. Add pan/zoom only if useful and functional.
3. Certificate: supporting, contradictory, missing evidence; seven epistemic dimensions; separate model prediction from reference annotation; source verified is not semantic entailment. Independently corroborated only with actual independent evidence. Flag unsupported causation.
4. Source viewer: exact original document text, original URL, offsets/hash from verifier, highlight exact verified spans only, search and previous/next; never use generated document mockups as evidence.
5. Benchmark: v1 and v2 toggles, true latest values from saved results, bar charts for exact status and dimension correctness, full comparison table, cumulative versus wall-clock timing labels, failure details, no misleading selective claims.
6. Report: publication-quality editorial layout, citations, uncertainty, methodology and limitations; connect actual export, optionally print stylesheet. Do not invent PDF support.
7. New/live investigation: real file import, question input, private API credential handling using existing server contract, token estimate, start/cancel if supported, actual streamed status, verified findings and report. No fake progress. Show errors and empty states. Recorded mode clearly labelled everywhere.

## Integration
Inspect existing `blindspot/server.py`, `engine.py`, `ingest.py`, `verifier_v2.py`, `blindspot/ui/index.html` and test files before editing. Known endpoints from prior report: `/api/health`, `/api/recorded`, `/api/doc`, `/api/investigate/live`, `/api/export`. Exact HTTP methods, bodies, query params and response shapes must be inspected locally; do not infer them from this package. Map actual fields into reusable components. Use current persisted artifacts; do not hardcode cases or outputs into the live pipeline. Serve static assets through existing server or existing build tooling. Prefer adopting the supplied CSS and layouts directly rather than asking another model to redesign. If framework migration is risky, retain vanilla HTML/JS. Ensure DOM insertion of untrusted source text is escaped (textContent or framework default escaping), keep credentials out of logs/localStorage, treat imported text as data not instructions.

## Acceptance checklist
- Existing backend and benchmark tests still pass; no benchmark modifications to improve presentation.
- Recorded/live modes are clearly separated; arbitrary import works in real live mode, with end-to-end Savant streaming test if access remains.
- Every source highlight matches actual exact offsets; no mocked quotes presented as verified.
- All screens navigable with keyboard; focus visible; contrast checked; no horizontal overflow except scrollable data tables.
- Capture actual 1440x900 and 1280x800 screenshots of overview, workspace, certificate, source viewer, benchmark, report, new/live. Also check 390px mobile layout. Inspect visually against supplied board, not merely test for zero errors.
- Preserve mixed benchmark results (v2 original map-reduce 5/8 vs full 4/8; full 3 causal overclaims). Report later improved results only if actually measured. No synthetic numbers from concept images.
- Export actual investigation, test missing files/network/model errors, sanitize personal data before publishing, verify redistribution rights.
- Return branch/commit, launch command, screenshots, test output, known blockers and changes from this reference. No publishing without explicit approval.
