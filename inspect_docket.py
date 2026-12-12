"""Download and measure NTSB DCA24MM031 (Francis Scott Key Bridge) docket PDFs."""
from __future__ import annotations
import html as html_mod
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import fitz
import tiktoken

OUT_DIR = Path(r"e:\avent\blindspot_gate")
DL_DIR = OUT_DIR / "downloads" / "DCA24MM031"
ENC = tiktoken.get_encoding("o200k_base")


def fetch_index() -> list[dict]:
    url = "https://data.ntsb.gov/Docket/?NTSBNumber=DCA24MM031"
    raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode("utf-8", "replace")
    (OUT_DIR / "dca24mm031_docket.html").write_text(raw, encoding="utf-8")
    links = re.findall(r'href="([^"]*docBLOB\?[^"]+)"', raw)
    items = []
    seen = set()
    for l in links:
        l_unesc = html_mod.unescape(l)
        m_id = re.search(r"ID=(\d+)", l_unesc)
        m_fn = re.search(r"FileName=([^&]+)", l_unesc)
        m_ext = re.search(r"FileExtension=([^&]+)", l_unesc)
        if not m_id:
            continue
        bid = m_id.group(1)
        if bid in seen:
            continue
        seen.add(bid)
        fname = urllib.request.unquote((m_fn.group(1) if m_fn else bid).replace("+", " "))
        ext = m_ext.group(1) if m_ext else "pdf"
        full_url = "https://data.ntsb.gov" + l_unesc if l_unesc.startswith("/") else l_unesc
        items.append({"id": bid, "filename": fname, "ext": ext, "url": full_url})
    return items


def download_and_measure(item: dict) -> dict:
    DL_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", item["filename"])[:80]
    fpath = DL_DIR / f"{item['id']}_{safe_name}.{item['ext']}"
    if not fpath.exists() or fpath.stat().st_size == 0:
        try:
            data = urllib.request.urlopen(urllib.request.Request(item["url"], headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
            fpath.write_bytes(data)
        except Exception as e:
            return {**item, "status": "download_error", "error": str(e)[:120], "tokens": 0, "pages": 0}

    if item["ext"].lower() != "pdf":
        return {**item, "status": "non_pdf", "bytes": fpath.stat().st_size, "tokens": 0, "pages": 0}

    try:
        doc = fitz.open(fpath)
        pages = len(doc)
        text = "\n".join(page.get_text("text") for page in doc)
        doc.close()
        norm = re.sub(r"\s+", " ", text).strip()
        toks = len(ENC.encode_ordinary(norm))
        return {
            **item,
            "status": "ok",
            "bytes": fpath.stat().st_size,
            "pages": pages,
            "chars": len(norm),
            "tokens": toks,
        }
    except Exception as e:
        return {**item, "status": "parse_error", "error": str(e)[:120], "tokens": 0, "pages": 0}


def main():
    items = fetch_index()
    print(f"Found {len(items)} unique docBLOB items in DCA24MM031", flush=True)
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(download_and_measure, items))

    total_toks = sum(r["tokens"] for r in results)
    ok_pdfs = [r for r in results if r["status"] == "ok"]
    zero_text = [r for r in ok_pdfs if r["tokens"] < 20]
    summary_keywords = ("factual", "report", "hearing", "board", "summary", "transcript", "group chairman")
    clean_toks = sum(
        r["tokens"]
        for r in ok_pdfs
        if not any(kw in r["filename"].lower() for kw in summary_keywords)
    )
    summary = {
        "docket": "DCA24MM031",
        "items_total": len(items),
        "ok_pdfs": len(ok_pdfs),
        "zero_text_scanned_pdfs": len(zero_text),
        "raw_o200k_tokens": total_toks,
        "clean_no_summary_hearing_tokens": clean_toks,
        "top_15_by_tokens": [
            {"id": r["id"], "filename": r["filename"], "pages": r["pages"], "tokens": r["tokens"]}
            for r in sorted(ok_pdfs, key=lambda x: -x["tokens"])[:15]
        ],
    }
    (OUT_DIR / "dca24mm031_measurement.json").write_text(
        json.dumps({"summary": summary, "items": results}, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
