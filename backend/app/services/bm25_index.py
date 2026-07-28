"""
Step 4 -- BM25 keyword index.

Unlike the Chroma embedding index (expensive to build, so built once
and committed to the repo), BM25 is just term-frequency statistics
over the corpus -- cheap enough to rebuild from data/processed/ every
time the backend starts. No persistence needed.
"""

import glob
import json
import re

from rank_bm25 import BM25Okapi

PROCESSED_DIR = "../data/processed"

TOKEN_RE = re.compile(r"[a-zA-Z]+")


def _tokenize(text: str) -> list[str]:
    """Simple lowercase word tokenizer. Good enough for BM25 -- it
    doesn't need the same care as the section-header regex since
    getting a token boundary slightly wrong just weakens one match
    signal, it doesn't silently corrupt data like the chunking bugs did."""
    return TOKEN_RE.findall(text.lower())


def load_all_chunks() -> list[dict]:
    chunks = []
    for path in sorted(glob.glob(f"{PROCESSED_DIR}/*_chunks.jsonl")):
        with open(path, encoding="utf-8") as f:
            for line in f:
                chunks.append(json.loads(line))
    return chunks


def build_bm25_index():
    """Returns (bm25_index, chunks) -- chunks is the same order as the
    index's internal corpus, so a result position maps directly back
    to chunks[i]."""
    chunks = load_all_chunks()
    tokenized_corpus = [_tokenize(c["text"]) for c in chunks]
    bm25 = BM25Okapi(tokenized_corpus)
    return bm25, chunks


if __name__ == "__main__":
    import time

    start = time.time()
    bm25, chunks = build_bm25_index()
    elapsed = time.time() - start
    print(f"Built BM25 index over {len(chunks)} chunks in {elapsed:.2f}s")

    query = "eviction without notice"
    tokenized_query = _tokenize(query)
    scores = bm25.get_scores(tokenized_query)

    top_n = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:3]
    print(f"\nTop 3 results for: {query!r}\n")
    for i in top_n:
        c = chunks[i]
        print(f"score={scores[i]:.2f}  {c['act_name']} - Section {c['section_number']} - {c['section_title']}")