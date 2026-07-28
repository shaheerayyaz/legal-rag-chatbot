"""
Runs once, during `docker build` (see Dockerfile's RUN step), never at
container runtime. Its only job is to force both models to download
and populate HF_HOME's cache, so that cache becomes part of the image
layer. If this script were instead called from main.py's lifespan
hook, the download would happen on first real request/startup against
ephemeral disk -- exactly the cold-start problem this exists to avoid.
"""

from sentence_transformers import SentenceTransformer, CrossEncoder

print("Prefetching embedding model (all-mpnet-base-v2)...")
SentenceTransformer("all-mpnet-base-v2")

print("Prefetching cross-encoder reranker (ms-marco-MiniLM-L-6-v2)...")
CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")

print("Both models cached successfully.")