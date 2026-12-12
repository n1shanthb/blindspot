"""Check which RLIT0000007 bug/reconciliation topics have contemporaneous FUJ+POL docs in corpus_frozen.txt."""
import json
import re
from pathlib import Path

CORPUS = Path(r"e:\avent\blindspot_gate\benchmark\corpus_frozen.txt").read_text(encoding="utf-8")
DOCS = CORPUS.split("\n\n=== DOCUMENT ")
DOCS = [("=== DOCUMENT " + d if not d.startswith("=== DOCUMENT ") else d) for d in DOCS if d.strip()]

TOPICS = {
    "receipts_payments_mismatch": r"receipts?\s+and\s+payments?\s+mis-?match|rpm|PC0204|PC0205",
    "callendar_square": r"callendar\s+square|falkirk",
    "suspense_account": r"suspense\s+account",
    "dalmellington": r"dalmellington|branch\s+outreach",
    "remming_in_out": r"remming\s+(?:in|out)",
    "phantom_transactions": r"phantom\s+transaction",
    "reconciliation_issue_neg_ctrl": r"reconciliation\s+(?:issue|error|mismatch|report)",
    "transaction_correction": r"transaction\s+correction|\bTC\b",
    "arq_audit_data": r"\bARQ\b|audit\s+(?:trail|data|record)",
    "recovery_issues": r"recovery\s+issue|transaction\s+recovery",
}

summary = {}
for name, pat in TOPICS.items():
    rx = re.compile(pat, re.IGNORECASE)
    hits = []
    for d in DOCS:
        head = d.splitlines()[0]
        m = rx.search(d)
        if m:
            did = head.split("|")[0].replace("=== DOCUMENT ", "").strip()
            title = head.split("| TITLE: ")[1].split(" | YEARS:")[0] if "| TITLE: " in head else ""
            snip = d[max(0, m.start() - 80) : m.end() + 120].replace("\n", " ")
            hits.append({"id": did, "title": title[:80], "snippet": snip[:180]})
    summary[name] = {"doc_hits": len(hits), "sample_hits": hits[:5]}

Path(r"e:\avent\blindspot_gate\benchmark\topic_coverage.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
for k, v in summary.items():
    print(f"{k}: {v['doc_hits']} docs", [h["id"] for h in v["sample_hits"][:4]])
