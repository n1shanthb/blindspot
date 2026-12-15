"""Priority 1: Strict pre-judgment date filtering, content screening, dedup, and frozen manifest."""
from __future__ import annotations
import hashlib
import json
import os
import re
import tarfile
from pathlib import Path
import tiktoken

BASE = Path(__file__).resolve().parent.parent.parent
ARC = Path(os.getenv("BLINDSPOT_ARCHIVE", BASE / "downloads/pohi-evidence.tar.gz"))
OUT_DIR = Path(os.getenv("BLINDSPOT_BUILD_DIR", BASE / "benchmark" / "rebuild"))
ENC = tiktoken.get_encoding("o200k_base")

# Hard content-level leakage patterns (retrospective judgments, inquiries, expert summaries)
LEAK_CONTENT_RE = re.compile(
    r"(?:"
    r"EWHC\s*\d+|Bates\s*(?:&|and)\s*Ors|Justice\s+Fraser|Mr\s+Justice\s+Fraser|"
    r"Horizon\s+Issues\s+Judgment|Judgment\s*\(No\.?\s*6\)|Summary\s+of\s+Bugs,\s*Errors|"
    r"Bug\s+Table|Group\s+Litigation|Second\s+Sight|Clarke\s+Advice|Simon\s+Clarke|"
    r"Criminal\s+Cases\s+Review\s+Commission|CCRC|Court\s+of\s+Appeal|"
    r"Public\s+Inquiry|Wyn\s+Williams|RLIT000|POL0002284|POL0011297|POL0046059|"
    r"witness\s+statement|first\s+statement|second\s+statement"
    r")",
    re.IGNORECASE,
)

EXCLUDE_TITLE_KW = (
    "witness statement", "first ws", "second ws", "third ws", "statement of",
    "judgment", "bates", "inquiry", "submission", "counsel", "advice",
    "second sight", "clarke", "report", "summary", "transcript", "hearing",
    "review of", "expert", "briefing note", "agreement", "codified", "schedule",
)

INCLUDE_TITLE_KW = (
    "peak", "kel", "known error", "arq", "audit", "suspense", "discrepancy",
    "transaction correction", "reconcil", "branch", "shortfall", "helpline",
    "call log", "release note", "incident", "defect", "bug", "error log",
    "remming", "callendar", "dalmellington", "receipts and payments", "phantom",
)

DATE_RE = re.compile(r"\b(?:1999|200[0-9]|201[0-5])\b")
POST_2015_RE = re.compile(r"\b20(?:1[6-9]|2[0-6])\b")


def parse_rst_meta(rst_text: str) -> dict:
    lines = [l.strip() for l in rst_text.splitlines() if l.strip()]
    title = lines[0] if lines else ""
    url_m = re.search(r"https?://\S+", rst_text)
    return {"title": title, "source_url": url_m.group(0) if url_m else ""}


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rst_meta = {}
    candidates = []

    with tarfile.open(ARC) as t:
        for m in t.getmembers():
            if not m.isfile():
                continue
            name = m.name.rsplit("/", 1)[-1]
            if name.endswith(".rst") and name != "index.rst":
                rst_meta[name[:-4]] = parse_rst_meta(t.extractfile(m).read().decode("utf-8", "replace"))
            elif name.endswith(".txt"):
                stem = name[:-4]
                if stem.startswith(("FUJ", "POL")) and 200 <= m.size <= 350000:
                    candidates.append((stem, m))

        seen_sha = set()
        seen_shingles = set()
        kept = []
        rejected_stats = {"title": 0, "post_2015_date": 0, "no_pre2016_date": 0, "content_leak": 0, "duplicate": 0}

        for stem, m in sorted(candidates, key=lambda x: x[0]):
            meta = rst_meta.get(stem, {"title": "", "source_url": ""})
            title = meta["title"]
            tl = title.lower()
            if any(ex in tl for ex in EXCLUDE_TITLE_KW) or not any(inc in tl for inc in INCLUDE_TITLE_KW):
                rejected_stats["title"] += 1
                continue

            raw = t.extractfile(m).read()
            text = raw.decode("utf-8", "replace")
            head = title + "\n" + text[:2500]

            # Strict pre-2016 date check (reject any doc with 2016-2026 dates in header/title, or litigation/copyright 2016-2021 in body)
            if POST_2015_RE.search(head) or re.search(r"(?:©|Copyright|issued|Schedule\s+6|letter\s+of)\s*[^\n]{0,30}\b20(?:1[6-9]|2[0-6])\b", text, re.IGNORECASE):
                rejected_stats["post_2015_date"] += 1
                continue
            if "quantitative approaches to horizon bugs" in tl:
                rejected_stats["content_leak"] += 1
                continue
            dates = DATE_RE.findall(head)
            if not dates:
                rejected_stats["no_pre2016_date"] += 1
                continue

            # Content-level screening across entire text
            if LEAK_CONTENT_RE.search(text):
                rejected_stats["content_leak"] += 1
                continue

            # Exact and near-duplicate detection (full sha + prefix shingle + mid-body shingle)
            norm = re.sub(r"\s+", " ", text).strip()
            sha = hashlib.sha256(norm.encode("utf-8")).hexdigest()
            shingle = hashlib.sha256(norm[:1200].lower().encode("utf-8")).hexdigest()
            mid_start = len(norm) // 3
            mid_shingle = hashlib.sha256(norm[mid_start : mid_start + 1200].lower().encode("utf-8")).hexdigest()
            if sha in seen_sha or shingle in seen_shingles or mid_shingle in seen_shingles:
                rejected_stats["duplicate"] += 1
                continue
            seen_sha.add(sha)
            seen_shingles.add(shingle)
            seen_shingles.add(mid_shingle)

            toks = len(ENC.encode_ordinary(text))
            kept.append({
                "id": stem,
                "prefix": "FUJ" if stem.startswith("FUJ") else "POL",
                "title": title[:160],
                "detected_years": sorted(set(dates)),
                "source_url": meta["source_url"],
                "sha256": sha,
                "bytes": len(raw),
                "o200k_tokens": toks,
                "text": text,
            })

    # Pack a coherent ~2.1M-2.3M token corpus (balanced FUJ technical/PEAK/KEL + POL branch/audit)
    fuj = [d for d in kept if d["prefix"] == "FUJ"]
    pol = [d for d in kept if d["prefix"] == "POL"]
    chosen = []
    tot_tok = 0
    # Interleave FUJ and POL up to ~2.2M tokens
    fi = pi = 0
    while tot_tok < 2_200_000 and (fi < len(fuj) or pi < len(pol)):
        if fi < len(fuj):
            chosen.append(fuj[fi]); tot_tok += fuj[fi]["o200k_tokens"]; fi += 1
        if tot_tok >= 2_200_000:
            break
        if pi < len(pol):
            chosen.append(pol[pi]); tot_tok += pol[pi]["o200k_tokens"]; pi += 1

    corpus_text = "\n\n".join(
        f"=== DOCUMENT {d['id']} | TITLE: {d['title']} | YEARS: {','.join(d['detected_years'])} ===\n{d['text']}"
        for d in chosen
    )
    (OUT_DIR / "corpus_frozen.txt").write_text(corpus_text, encoding="utf-8")

    manifest = {
        "total_kept_pool": len(kept),
        "total_kept_pool_tokens": sum(d["o200k_tokens"] for d in kept),
        "rejected_stats": rejected_stats,
        "frozen_doc_count": len(chosen),
        "frozen_fuj_count": sum(1 for d in chosen if d["prefix"] == "FUJ"),
        "frozen_pol_count": sum(1 for d in chosen if d["prefix"] == "POL"),
        "frozen_o200k_tokens": tot_tok,
        "documents": [{k: v for k, v in d.items() if k != "text"} for d in chosen],
    }
    (OUT_DIR / "corpus_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "documents"}, indent=2))


if __name__ == "__main__":
    main()
