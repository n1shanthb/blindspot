"""Arbitrary operational evidence ingestion, normalization, deduplication, and indexing."""
from __future__ import annotations
import hashlib
import re
from pathlib import Path
import tiktoken

ENC = tiktoken.get_encoding("o200k_base")
ID_PAT = re.compile(r"\b(?:PC\d{6,7}|FAD\s*\d{5,6}|KEL\s+[A-Za-z0-9]+|HNG-X\s*[\d.]+|T\d{2}|CI\d[A-Za-z0-9_]+)\b", re.IGNORECASE)
YEAR_PAT = re.compile(r"\b(?:199\d|20[0-2]\d)\b")


def ingest_documents(raw_docs: list[dict]) -> dict:
    """Normalize, deduplicate, and index arbitrary text-based operational records."""
    seen_sha = set()
    seen_shingles = set()
    accepted = []
    duplicates = []

    for idx, item in enumerate(raw_docs):
        did = (item.get("id") or f"DOC_{idx+1:04d}").strip()
        title = (item.get("title") or did).strip()
        text = item.get("text") or ""
        source_url = item.get("source_url") or ""

        norm = re.sub(r"\s+", " ", text).strip()
        if not norm:
            continue
        sha = hashlib.sha256(norm.encode("utf-8")).hexdigest()
        shingle = hashlib.sha256(norm[:1200].lower().encode("utf-8")).hexdigest()
        if sha in seen_sha or shingle in seen_shingles:
            duplicates.append({"id": did, "reason": "exact_or_near_duplicate", "sha256": sha})
            continue
        seen_sha.add(sha)
        seen_shingles.add(shingle)

        toks = len(ENC.encode_ordinary(text))
        years = sorted(set(YEAR_PAT.findall(title + "\n" + text[:2500])))
        refs = sorted(set(m.group(0) for m in ID_PAT.finditer(text)))[:25]
        accepted.append({
            "id": did,
            "title": title[:180],
            "source_url": source_url,
            "sha256": sha,
            "bytes": len(text.encode("utf-8")),
            "o200k_tokens": toks,
            "years": years,
            "extracted_refs": refs,
            "text": text,
        })

    return {
        "accepted_count": len(accepted),
        "duplicate_count": len(duplicates),
        "total_o200k_tokens": sum(d["o200k_tokens"] for d in accepted),
        "documents": accepted,
        "duplicates": duplicates,
    }


def assemble_global_context(documents: list[dict], max_tokens: int = 2_400_000) -> tuple[str, list[dict]]:
    """Pack authentic documents within supported model token budget."""
    packed = []
    included = []
    used = 0
    for d in documents:
        if used + d["o200k_tokens"] > max_tokens:
            continue
        packed.append(f"=== DOCUMENT {d['id']} | TITLE: {d['title']} | YEARS: {','.join(d.get('years', []))} ===\n{d['text']}")
        included.append({k: v for k, v in d.items() if k != "text"})
        used += d["o200k_tokens"]
    return "\n\n".join(packed), included
