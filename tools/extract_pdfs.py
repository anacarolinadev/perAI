"""Extract text from the source PDFs into data/raw_text/ (UTF-8)."""
import json
import os
import re
from pathlib import Path
from pypdf import PdfReader

RAIZ = Path(__file__).resolve().parents[1]
BASE = str(RAIZ)
OUT = str(RAIZ / "data" / "raw_text")
os.makedirs(OUT, exist_ok=True)

manifest = []
for root, _, files in os.walk(BASE):
    for name in sorted(files):
        if not name.lower().endswith(".pdf"):
            continue
        src = os.path.join(root, name)
        rel = os.path.relpath(src, BASE)
        try:
            reader = PdfReader(src)
            pages = []
            for page in reader.pages:
                pages.append(page.extract_text() or "")
            text = "\n".join(pages)
        except Exception as exc:  # pragma: no cover - defensive
            print("ERROR", rel, exc)
            text = ""
        slug = re.sub(r"[^A-Za-z0-9._-]+", "_", rel)
        dst = os.path.join(OUT, slug + ".txt")
        with open(dst, "w", encoding="utf-8") as fh:
            fh.write(text)
        manifest.append({"pdf": rel, "chars": len(text), "txt": dst})
        print(f"{rel} -> {len(text)} chars")

with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as fh:
    json.dump(manifest, fh, ensure_ascii=False, indent=2)
