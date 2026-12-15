"""Restore the Data Journal reader from the frozen manifest without resampling."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
import urllib.request

BASE = Path(__file__).resolve().parent.parent.parent
ARCHIVE = Path(os.getenv("BLINDSPOT_ARCHIVE", BASE / "downloads/pohi-evidence.tar.gz"))
OUTPUT = Path(os.getenv("BLINDSPOT_CORPUS_DIR", BASE / "benchmark")) / "corpus_frozen.txt"
URL = "https://codeload.github.com/dracos/pohi-evidence/tar.gz/a3b94ffdb562315daef5207ffc564f23e0f0215e"
CORPUS_SHA = "898744200c0fae8fb452c49e0b8699417add83c7dff59b3f6e96d44b5f54f274"


def verify(text):
    if hashlib.sha256(text.encode("utf8")).hexdigest() != CORPUS_SHA:
        raise ValueError("Unexpected frozen corpus hash. Existing files were left intact.")


def restore(archive, documents):
    expected = {d["id"] + ".txt": d for d in documents}
    bodies = {}
    with tarfile.open(archive, "r|gz") as stream:
        for member in stream:
            doc = expected.get(member.name.rsplit("/", 1)[-1])
            if not doc or not member.isfile():
                continue
            if member.size != doc["bytes"] or doc["id"] in bodies:
                raise ValueError("Unexpected size or duplicate for " + doc["id"])
            body = stream.extractfile(member).read().decode("utf8", "replace")
            normalized = re.sub(r"\s+", " ", body).strip()
            if hashlib.sha256(normalized.encode("utf8")).hexdigest() != doc["sha256"]:
                raise ValueError("Source mismatch for " + doc["id"])
            bodies[doc["id"]] = body
    if len(bodies) != len(documents):
        raise ValueError(f"Found {len(bodies)} of {len(documents)} required records")
    text = "\n\n".join(
        f"=== DOCUMENT {d['id']} | TITLE: {d['title']} | YEARS: {','.join(d['detected_years'])} ===\n{bodies[d['id']]}"
        for d in documents
    )
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    verify(text)
    return text


def main():
    if OUTPUT.exists():
        verify(OUTPUT.read_text(encoding="utf8"))
        print("Verified existing corpus:", OUTPUT)
        return
    documents = json.loads((BASE / "benchmark/corpus_manifest.json").read_text(encoding="utf8"))["documents"]
    if ARCHIVE.exists():
        text = restore(ARCHIVE, documents)
    else:
        ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
        print("Downloading the pinned Horizon archive (~149 MB)...", flush=True)
        with tempfile.TemporaryDirectory(dir=ARCHIVE.parent) as tmp:
            download = Path(tmp) / "archive.tar.gz"
            with urllib.request.urlopen(URL, timeout=120) as response, download.open("wb") as f:
                shutil.copyfileobj(response, f)
            text = restore(download, documents)
            download.replace(ARCHIVE)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as tmp:
        staged = Path(tmp) / OUTPUT.name
        staged.write_bytes(text.encode("utf8"))
        staged.replace(OUTPUT)
    print(f"Verified {len(documents)} exhibits and restored {OUTPUT}")


if __name__ == "__main__":
    main()
