"""Build Priority 4 held-out benchmark (H1-H8) and Priority 5 nested scaling corpora (500K/1M/2M/3M)."""
from __future__ import annotations
import json
import re
import tarfile
from pathlib import Path
import tiktoken

BASE = Path(__file__).resolve().parent.parent.parent
BENCH = BASE / "benchmark"
ARC = BASE / "downloads" / "pohi-evidence.tar.gz"
ENC = tiktoken.get_encoding("o200k_base")

from build_corpus import LEAK_CONTENT_RE, EXCLUDE_TITLE_KW, INCLUDE_TITLE_KW, DATE_RE, POST_2015_RE, parse_rst_meta


def extract_all_705_screened() -> list[dict]:
    rst_meta = {}
    docs = []
    with tarfile.open(ARC) as t:
        for m in t.getmembers():
            if not m.isfile():
                continue
            name = m.name.rsplit("/", 1)[-1]
            if name.endswith(".rst") and name != "index.rst":
                rst_meta[name[:-4]] = parse_rst_meta(t.extractfile(m).read().decode("utf-8", "replace"))

    seen_sha = set()
    with tarfile.open(ARC) as t:
        for m in t.getmembers():
            if not m.isfile():
                continue
            name = m.name.rsplit("/", 1)[-1]
            if not name.endswith(".txt"):
                continue
            stem = name[:-4]
            if not stem.startswith(("FUJ", "POL")) or not (200 <= m.size <= 350000):
                continue
            meta = rst_meta.get(stem, {"title": "", "source_url": ""})
            tl = meta["title"].lower()
            if any(ex in tl for ex in EXCLUDE_TITLE_KW) or not any(inc in tl for inc in INCLUDE_TITLE_KW):
                continue
            raw = t.extractfile(m).read()
            text = raw.decode("utf-8", "replace")
            head = meta["title"] + "\n" + text[:2500]
            if POST_2015_RE.search(head) or re.search(r"(?:©|Copyright|issued|Schedule\s+6|letter\s+of)\s*[^\n]{0,30}\b20(?:1[6-9]|2[0-6])\b", text, re.IGNORECASE):
                continue
            if "quantitative approaches to horizon bugs" in tl or not DATE_RE.findall(head) or LEAK_CONTENT_RE.search(text):
                continue
            import hashlib
            norm = re.sub(r"\s+", " ", text).strip()
            sha = hashlib.sha256(norm.encode("utf-8")).hexdigest()
            if sha in seen_sha:
                continue
            seen_sha.add(sha)
            toks = len(ENC.encode_ordinary(text))
            docs.append({
                "id": stem,
                "title": meta["title"][:160],
                "years": sorted(set(DATE_RE.findall(head))),
                "source_url": meta["source_url"],
                "sha256": sha,
                "o200k_tokens": toks,
                "text": text,
            })
    docs.sort(key=lambda x: x["id"])
    return docs


def pack(docs: list[dict]) -> str:
    return "\n\n".join(
        f"=== DOCUMENT {d['id']} | TITLE: {d['title']} | YEARS: {','.join(d['years'])} ===\n{d['text']}"
        for d in docs
    )


def main():
    all_docs = extract_all_705_screened()
    by_id = {d["id"]: d for d in all_docs}
    frozen_ids = {d["id"] for d in json.loads((BENCH / "corpus_manifest.json").read_text(encoding="utf-8"))["documents"]}
    dev_gt = json.loads((BENCH / "frozen_ground_truth_v2.json").read_text(encoding="utf-8"))
    dev_req = {did for c in dev_gt["cases"] for did in c["required_doc_ids"]}

    # 1. Build Held-Out Corpus (~2.1M tokens): all 271 unfrozen docs + non-dev-required background docs
    unfrozen = [d for d in all_docs if d["id"] not in frozen_ids]
    bg = [d for d in all_docs if d["id"] in frozen_ids and d["id"] not in dev_req]
    heldout_docs = list(unfrozen)
    tok = sum(d["o200k_tokens"] for d in heldout_docs)
    for d in bg:
        if tok >= 2_100_000:
            break
        heldout_docs.append(d)
        tok += d["o200k_tokens"]
    (BENCH / "corpus_heldout.txt").write_text(pack(heldout_docs), encoding="utf-8")

    # 2. Build Nested Scaling Corpora (500K -> 1M -> 2M -> 3M) around the 17 dev required_doc_ids
    core_docs = [by_id[did] for did in sorted(dev_req) if did in by_id]
    rest_docs = [d for d in all_docs if d["id"] not in dev_req]
    targets = [("500k", 500_000), ("1m", 1_000_000), ("2m", 2_000_000), ("3m", 3_100_000)]
    scale_summary = {}
    for label, cap in targets:
        cur = list(core_docs)
        t = sum(d["o200k_tokens"] for d in cur)
        for d in rest_docs:
            if t + d["o200k_tokens"] > cap:
                continue
            cur.append(d)
            t += d["o200k_tokens"]
        (BENCH / f"corpus_scale_{label}.txt").write_text(pack(cur), encoding="utf-8")
        scale_summary[label] = {"docs": len(cur), "o200k_tokens": t}

    summary = {
        "total_screened_docs": len(all_docs),
        "heldout_docs": len(heldout_docs),
        "heldout_o200k_tokens": tok,
        "scaling_corpora": scale_summary,
    }
    (BENCH / "heldout_and_scaling_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
