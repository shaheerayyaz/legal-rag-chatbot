"""
Step 3 -- embed every chunk and build a persistent local ChromaDB index.

Uses all-mpnet-base-v2 (symmetric encoder -- same encoding function for
queries and documents, no special query-prefix required, which removes
a whole class of "works but silently degrades" failure mode). Runs
locally, free, no API key.

This index is built ONCE and the resulting files get committed to the
repo -- free-tier hosting wipes local disk on restart, so this step is
never re-run at request time in production.
"""

import glob
import json
import os

import chromadb
from sentence_transformers import SentenceTransformer

PROCESSED_DIR = "../data/processed"
CHROMA_DB_PATH = "../data/index/chroma"
COLLECTION_NAME = "ict_legal_chunks"
EMBEDDING_MODEL = "all-mpnet-base-v2"


def load_all_chunks() -> list[dict]:
    chunks = []
    pattern = os.path.join(PROCESSED_DIR, "*_chunks.jsonl")
    files = sorted(glob.glob(pattern))
    if not files:
        raise FileNotFoundError(f"No chunk files found matching {pattern} -- run chunking first.")
    for path in files:
        with open(path, encoding="utf-8") as f:
            for line in f:
                chunks.append(json.loads(line))
    return chunks


def build_index() -> None:
    chunks = load_all_chunks()
    print(f"Loaded {len(chunks)} chunks from {PROCESSED_DIR}")

    ids = [c["chunk_id"] for c in chunks]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate chunk_id found across Acts -- fix before embedding.")

    print(f"Loading embedding model '{EMBEDDING_MODEL}' (first run downloads ~420MB, be patient)...")
    model = SentenceTransformer(EMBEDDING_MODEL)

    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

    # Fresh build every run -- delete any existing collection with this
    # name first so re-running doesn't duplicate or leave stale chunks
    # behind from a previous version of the corpus.
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = client.create_collection(COLLECTION_NAME)

    texts = [c["text"] for c in chunks]
    metadatas = [
        {
            "act_name": c["act_name"],
            "act_slug": c["act_slug"],
            "section_number": c["section_number"],
            "section_title": c["section_title"],
            "is_definitions_section": c["is_definitions_section"],
        }
        for c in chunks
    ]

    print("Embedding all chunks (a few minutes on CPU, this is normal)...")
    embeddings = model.encode(texts, show_progress_bar=True, batch_size=32).tolist()

    print("Writing to ChromaDB...")
    BATCH = 200
    for i in range(0, len(ids), BATCH):
        collection.add(
            ids=ids[i:i + BATCH],
            embeddings=embeddings[i:i + BATCH],
            documents=texts[i:i + BATCH],
            metadatas=metadatas[i:i + BATCH],
        )

    print(f"Done. Collection '{COLLECTION_NAME}' now has {collection.count()} chunks.")


if __name__ == "__main__":
    build_index()