# Blindspot / Data Journal — frontend handoff

Selected direction 07. This package is a design implementation reference, not a replacement backend. Open `reference/selected-design.png` first. Then serve this folder with `python -m http.server 8080` and open `http://localhost:8080/frontend/`. No dependencies, no API calls, no credentials. The HTML/CSS/JS reference includes navigation, case selection, evidence diagram, source excerpt selection, benchmark table, import preview and reference Markdown export. Live investigation is intentionally disabled until connected to the existing backend.

## Contents
- `reference/`: original exploration and selected expansion boards (concept art; not evidence or accurate benchmark data).
- `assets/`: editable SVG logo, paper grid and decorative contour illustration.
- `frontend/`: responsive working visual reference and CSS tokens.
- `IMPLEMENTATION.md`: exact handoff instructions and acceptance criteria.
- `design-tokens.json`: portable semantic tokens.

No Figma source, original Horizon records, backend repository or fonts are bundled. The generated concept board contains illustrative benchmark values and mock source text; never copy those into production. Use current backend artifacts. The reference frontend uses reported v2 metrics and explicitly labels excerpts and ground truth. It is not a verified research result or a live service.
