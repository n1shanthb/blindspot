"""Arbitrary operational evidence ingestion, normalization, deduplication, and indexing."""
from __future__ import annotations
import base64
import hashlib
import io
import json
import os
import tempfile
from functools import lru_cache
from pathlib import Path
import re
import tiktoken

@lru_cache(maxsize=1)
def local_tokenizer():
    """Use o200k when its vocabulary is available locally."""
    cache = os.environ.get("TIKTOKEN_CACHE_DIR", os.environ.get("DATA_GYM_CACHE_DIR"))
    if cache is None:
        cache = str(Path(tempfile.gettempdir()) / "data-gym-cache")
    url = "https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken"
    cached = Path(cache) / hashlib.sha1(url.encode()).hexdigest()
    expected = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
    if cache and cached.is_file() and hashlib.sha256(cached.read_bytes()).hexdigest() == expected:
        return tiktoken.get_encoding("o200k_base")
    return None


def count_tokens(text):
    tokenizer = local_tokenizer()
    if tokenizer:
        return len(tokenizer.encode_ordinary(text))
    return (len(text.encode("utf-8")) + 2) // 3


def token_estimate_method():
    return "o200k_base" if local_tokenizer() else "UTF-8 bytes / 3 (rounded up)"

ID_PAT = re.compile(
    r"\b(?:[A-Z]{2,6}-\d{2,8}|PC\d{6,7}|FAD\s*\d{5,6}|KEL\s+[A-Za-z0-9]+|HNG-X\s*[\d.]+|T\d{2}|CI\d[A-Za-z0-9_]+)\b",
    re.IGNORECASE,
)
YEAR_PAT = re.compile(r"\b(?:199\d|20[0-2]\d)\b")
MAX_DOC_BYTES = 25 * 1024 * 1024


def _decode_text_bytes(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def extract_document_text(item: dict) -> tuple[str, dict]:
    """Extract normalized text and provenance metadata from text or base64 binary upload."""
    name = (item.get("filename") or item.get("title") or item.get("id") or "document.txt").strip()
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ".txt"
    meta_extra = {"format": ext.lstrip(".") or "txt", "page_count": None}

    if item.get("text") is not None and not item.get("content_base64"):
        txt = str(item.get("text") or "")
        if ext == ".json" and txt.strip():
            try:
                parsed = json.loads(txt)
                txt = json.dumps(parsed, indent=2, ensure_ascii=False)
            except Exception:
                pass
        return txt, meta_extra

    b64 = item.get("content_base64") or ""
    if not b64:
        return "", meta_extra
    try:
        raw = base64.b64decode(b64, validate=True)
    except Exception as exc:
        raise ValueError(f"Malformed base64 upload for {name}: {exc}") from exc

    if len(raw) > MAX_DOC_BYTES:
        raise ValueError(f"{name} exceeds {MAX_DOC_BYTES // (1024 * 1024)} MB per-file limit")

    if ext == ".pdf":
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(raw))
        pages = []
        for idx, page in enumerate(reader.pages, start=1):
            ptxt = (page.extract_text() or "").strip()
            if ptxt:
                pages.append(f"[Page {idx}]\n{ptxt}")
        meta_extra["page_count"] = len(reader.pages)
        if not pages:
            raise ValueError(f"{name}: PDF contains no extractable text (scanned/image-only PDFs are unsupported)")
        return "\n\n".join(pages), meta_extra

    if ext == ".docx":
        import docx
        doc = docx.Document(io.BytesIO(raw))
        parts = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for tbl in doc.tables:
            for row in tbl.rows:
                cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        if not parts:
            raise ValueError(f"{name}: DOCX contains no extractable text")
        return "\n".join(parts), meta_extra

    if ext in {".txt", ".md", ".rst", ".csv", ".json", ".log"}:
        txt = _decode_text_bytes(raw)
        if ext == ".json" and txt.strip():
            try:
                parsed = json.loads(txt)
                txt = json.dumps(parsed, indent=2, ensure_ascii=False)
            except Exception as exc:
                raise ValueError(f"{name}: malformed JSON ({exc})") from exc
        return txt, meta_extra

    raise ValueError(f"{name}: unsupported format '{ext}' (supported: txt, md, rst, csv, json, log, pdf, docx)")


def ingest_documents(raw_docs: list[dict]) -> dict:
    """Normalize, deduplicate, and index arbitrary operational records."""
    seen_sha = set()
    seen_shingles = set()
    accepted = []
    duplicates = []
    skipped = []

    for idx, item in enumerate(raw_docs):
        did = (item.get("id") or f"DOC_{idx+1:04d}").strip()
        title = (item.get("title") or did).strip()
        source_url = item.get("source_url") or ""

        try:
            text, fmt_meta = extract_document_text(item)
        except Exception as exc:
            skipped.append({"id": did, "reason": str(exc)})
            continue

        norm = re.sub(r"\s+", " ", text).strip()
        if not norm:
            skipped.append({"id": did, "reason": "empty_document"})
            continue

        sha = hashlib.sha256(norm.encode("utf-8")).hexdigest()
        shingle = hashlib.sha256(norm[:1200].lower().encode("utf-8")).hexdigest()
        if sha in seen_sha or shingle in seen_shingles:
            duplicates.append({"id": did, "reason": "exact_or_near_duplicate", "sha256": sha})
            continue
        seen_sha.add(sha)
        seen_shingles.add(shingle)

        toks = count_tokens(text)
        years = sorted(set(YEAR_PAT.findall(title + "\n" + text[:2500])))
        refs = sorted(set(m.group(0) for m in ID_PAT.finditer(text)))[:25]
        prefix_m = re.match(r"^([A-Za-z]{2,8})", did)
        prefix = prefix_m.group(1).upper() if prefix_m else "DOC"

        accepted.append({
            "id": did,
            "prefix": prefix,
            "title": title[:180],
            "source_url": source_url,
            "sha256": sha,
            "bytes": len(text.encode("utf-8")),
            "o200k_tokens": toks,
            "detected_years": years,
            "years": years,
            "extracted_refs": refs,
            "format": fmt_meta["format"],
            "page_count": fmt_meta["page_count"],
            "text": text,
        })

    return {
        "accepted_count": len(accepted),
        "duplicate_count": len(duplicates),
        "skipped_count": len(skipped),
        "total_o200k_tokens": sum(d["o200k_tokens"] for d in accepted),
        "documents": accepted,
        "duplicates": duplicates,
        "skipped": skipped,
    }


def assemble_global_context(documents: list[dict], max_tokens: int = 2_400_000) -> tuple[str, list[dict], list[dict]]:
    """Pack authentic documents within supported model token budget, returning omitted docs explicitly."""
    packed = []
    included = []
    omitted = []
    used = 0
    for d in documents:
        if used + d["o200k_tokens"] > max_tokens:
            omitted.append({"id": d["id"], "o200k_tokens": d["o200k_tokens"], "reason": "exceeds_context_budget"})
            continue
        packed.append(f"=== DOCUMENT {d['id']} | TITLE: {d['title']} | YEARS: {','.join(d.get('years', []))} ===\n{d['text']}")
        included.append({k: v for k, v in d.items() if k != "text"})
        used += d["o200k_tokens"]
    return "\n\n".join(packed), included, omitted
