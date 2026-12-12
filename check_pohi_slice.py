"""Check coherent, leakage-free FUJ+POL operational slice in pohi-evidence."""
import json
import re
import tarfile
from pathlib import Path
import tiktoken

ARC = Path(r"e:\avent\blindspot_gate\downloads\pohi-evidence.tar.gz")
ENC = tiktoken.get_encoding("o200k_base")

EXCLUDE_TITLE_KW = (
    "witness statement", "first ws", "second ws", "third ws", "statement of",
    "judgment", "bates", "inquiry", "submission", "counsel", "advice",
    "second sight", "clarke", "report", "summary", "transcript", "hearing",
    "review of", "expert", "briefing note",
)

INCLUDE_TITLE_KW = (
    "peak", "kel", "known error", "arq", "audit", "suspense", "discrepancy",
    "transaction correction", "reconcil", "horizon", "branch", "shortfall",
    "balance", "ledger", "ssc", "helpline", "call log", "release note",
    "incident", "defect", "bug", "error log", "agreement", "schedule",
)


def main():
    rst_titles = {}
    txt_bytes = {}
    with tarfile.open(ARC) as t:
        for m in t.getmembers():
            if not m.isfile():
                continue
            name = m.name.rsplit("/", 1)[-1]
            if name.endswith(".rst") and name != "index.rst":
                txt = t.extractfile(m).read().decode("utf-8", "replace")
                title = txt.strip().splitlines()[0] if txt.strip() else ""
                rst_titles[name[:-4]] = title
            elif name.endswith(".txt"):
                stem = name[:-4]
                if stem.startswith(("FUJ", "POL")):
                    txt_bytes[stem] = m.size

    selected = []
    for stem, sz in txt_bytes.items():
        title = rst_titles.get(stem, "")
        tl = title.lower()
        if any(ex in tl for ex in EXCLUDE_TITLE_KW):
            continue
        if any(inc in tl for inc in INCLUDE_TITLE_KW):
            selected.append((stem, sz, title))

    # Measure exact o200k_base tokens for selected slice (cap or inspect)
    total_bytes = sum(x[1] for x in selected)
    # Also compute exact tokens for all FUJ+POL matching items up to ~2.5M tokens
    selected.sort(key=lambda x: x[0])
    exact_tokens = 0
    slice_items = []
    with tarfile.open(ARC) as t:
        want = {f"{s}.txt": (s, tit) for s, _, tit in selected}
        for m in t.getmembers():
            if not m.isfile():
                continue
            name = m.name.rsplit("/", 1)[-1]
            if name in want:
                stem, tit = want[name]
                text = t.extractfile(m).read().decode("utf-8", "replace")
                tok = len(ENC.encode_ordinary(text))
                exact_tokens += tok
                slice_items.append({"id": stem, "title": tit[:120], "tokens": tok})

    out = {
        "matching_files": len(slice_items),
        "total_bytes": total_bytes,
        "total_o200k_tokens": exact_tokens,
        "fuj_files": sum(1 for x in slice_items if x["id"].startswith("FUJ")),
        "fuj_tokens": sum(x["tokens"] for x in slice_items if x["id"].startswith("FUJ")),
        "pol_files": sum(1 for x in slice_items if x["id"].startswith("POL")),
        "pol_tokens": sum(x["tokens"] for x in slice_items if x["id"].startswith("POL")),
        "sample_items": slice_items[:20],
    }
    Path(r"e:\avent\blindspot_gate\pohi_slice_check.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "sample_items"}, indent=2))
    for s in out["sample_items"][:10]:
        print(s["id"], s["tokens"], s["title"])


if __name__ == "__main__":
    main()
