"""Audit C1 (POL00001313 vs POL00028898) and C6/C7 across raw corpus and Arms A, B, C."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
CORPUS = (BASE / "benchmark" / "corpus_frozen.txt").read_text(encoding="utf-8")
DOCS = {}
for blk in CORPUS.split("\n\n=== DOCUMENT "):
    if not blk.strip():
        continue
    did = blk.split("|")[0].replace("=== DOCUMENT ", "").strip()
    DOCS[did] = blk

audit = {
    "source_docs": {
        "POL00001313_excerpt": DOCS.get("POL00001313", "")[:2200],
        "POL00028898_excerpt": DOCS.get("POL00028898", "")[:2200],
        "FUJ00001367_excerpt": DOCS.get("FUJ00001367", "")[:1200],
        "FUJ00001967_excerpt": DOCS.get("FUJ00001967", "")[:1200],
    },
    "arm_A_C1": None,
    "arm_B_C1": None,
    "arm_C_reduce_C1": None,
    "arm_C_map_mentions_of_POL00001313_or_POL00028898": [],
}

for arm_key, fname in [
    ("arm_A_C1", "arm_A_full_context.json"),
    ("arm_B_C1", "arm_B_round2.json"),
    ("arm_C_reduce_C1", "arm_C_reduce.json"),
]:
    d = json.loads((BASE / "runs" / fname).read_text(encoding="utf-8"))
    certs = json.loads(d["output"])["certificates"]
    audit[arm_key] = next((c for c in certs if c["case_id"] == "C1_RPM_BRANCH_106129_HNGX"), None)

for i in range(12):
    p = BASE / "runs" / f"arm_C_map_{i}.json"
    if not p.exists():
        continue
    d = json.loads(p.read_text(encoding="utf-8"))
    recs = json.loads(d["output"]).get("extracted_records", [])
    for r in recs:
        if r.get("doc_id") in ("POL00001313", "POL00028898") or "106129" in json.dumps(r) or "138824" in json.dumps(r) or "pc0204765" in json.dumps(r).lower() or "pc0153498" in json.dumps(r).lower():
            audit["arm_C_map_mentions_of_POL00001313_or_POL00028898"].append({"chunk": i, **r})

(BASE / "runs" / "c1_c6_c7_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
print("Wrote runs/c1_c6_c7_audit.json")
print("Arm A C1 status:", audit["arm_A_C1"]["final_epistemic_status"])
print("Arm B C1 status:", audit["arm_B_C1"]["final_epistemic_status"])
print("Arm C reduce C1 status:", audit["arm_C_reduce_C1"]["final_epistemic_status"])
print("Arm C map mentions count:", len(audit["arm_C_map_mentions_of_POL00001313_or_POL00028898"]))
for m in audit["arm_C_map_mentions_of_POL00001313_or_POL00028898"]:
    print("  chunk", m["chunk"], m["doc_id"], "|", m["software_version_and_period"], "|", m["claim_or_finding"][:120])
