"""
Step 2a -- PDF -> raw text.

Deliberately kept separate from chunking: PDF extraction quality varies
(footnote numbering, page-break artifacts, stray brackets from
amendment markers), and you need to actually look at the .txt output
before trusting the chunker against it. Don't skip inspecting these
files the first time you run this.
"""

import sys
import os
import pdfplumber

from app.core.acts_registry import ACTS, get_act_by_slug


def extract_pdf_text(pdf_path: str) -> str:
    pages_text = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            pages_text.append(f"--- PAGE {i} ---\n{text}")
    return "\n".join(pages_text)


def extract_act(raw_dir: str, out_dir: str, slug: str) -> str:
    act = get_act_by_slug(slug)
    pdf_path = os.path.join(raw_dir, act.filename)
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(
            f"Expected PDF at {pdf_path} -- check data/raw/ and acts_registry.py filenames match."
        )

    text = extract_pdf_text(pdf_path)
    out_path = os.path.join(out_dir, f"{act.slug}_raw.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    return out_path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m app.services.pdf_extract <act_slug>")
        print("Available slugs:", ", ".join(a.slug for a in ACTS))
        sys.exit(1)

    slug = sys.argv[1]
    out_path = extract_act(raw_dir="../data/raw", out_dir="../data/processed", slug=slug)
    print(f"Extracted text written to: {out_path}")