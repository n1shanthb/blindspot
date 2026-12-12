"""Inspect dracos/pohi-evidence URN prefixes, token counts, and sample headers."""
import json
import re
import tarfile
from collections import defaultdict
from pathlib import Path
import tiktoken

ARC = Path(r"e:\avent\blindspot_gate\downloads\pohi-evidence.tar.gz")
ENC = tiktoken.get_encoding("o200k_base")


def main():
    by_prefix = defaultdict(lambda: {"files": 0, "bytes": 0, "samples": []})
    rst_titles = {}
    with tarfile.open(ARC) as t:
        for m in t.getmembers():
            if not m.isfile():
                continue
            name = m.name.rsplit("/", 1)[-1]
            if name.endswith(".rst") and name not in ("index.rst",):
                txt = t.extractfile(m).read().decode("utf-8", "replace")
                title = txt.strip().splitlines()[0] if txt.strip() else ""
                rst_titles[name[:-4]] = title[:120]
            elif name.endswith(".txt"):
                stem = name[:-4]
                pref = re.match(r"^[A-Za-z]+", stem)
                p = pref.group(0) if pref else "OTHER"
                by_prefix[p]["files"] += 1
                by_prefix[p]["bytes"] += m.size
                if len(by_prefix[p]["samples"]) < 5:
                    by_prefix[p]["samples"].append(stem)

    # Sort by bytes descending and print top 20 prefixes
    ranked = sorted(by_prefix.items(), key=lambda x: -x[1]["bytes"])[:20]
    out = []
    for p, info in ranked:
        out.append({
            "prefix": p,
            "files": info["files"],
            "bytes": info["bytes"],
            "approx_tokens_div4": info["bytes"] // 4,
            "samples": [{s: rst_titles.get(s, "")} for s in info["samples"]],
        })
    Path(r"e:\avent\blindspot_gate\pohi_prefixes.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out[:12], indent=2))


if __name__ == "__main__":
    main()
