"""
Step 5 -- hybrid retrieval: BM25 + dense fused via Reciprocal Rank Fusion.

RRF combines two ranked lists using only rank position, not raw score
-- this avoids having to normalize BM25's unbounded term-frequency
scores against Chroma's distance-based scores, two incompatible scales.
Formula: each chunk's fused score = sum over both rankers of
1 / (k + rank), where a lower rank (closer to top) contributes more.
"""

import chromadb
from sentence_transformers import SentenceTransformer

from app.services.bm25_index import build_bm25_index, _tokenize

CHROMA_DB_PATH = "../data/index/chroma"
COLLECTION_NAME = "ict_legal_chunks"
EMBEDDING_MODEL = "all-mpnet-base-v2"

RRF_K = 60  # standard RRF constant -- dampens the impact of any single rank position


class HybridRetriever:
    def __init__(self):
        print("Loading embedding model...")
        self.model = SentenceTransformer(EMBEDDING_MODEL)

        print("Loading Chroma index...")
        client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
        self.collection = client.get_collection(COLLECTION_NAME)

        print("Building BM25 index...")
        self.bm25, self.bm25_chunks = build_bm25_index()
        self.chunk_by_id = {c["chunk_id"]: c for c in self.bm25_chunks}

    def _dense_search(self, query: str, top_k: int) -> list[str]:
        """Returns a ranked list of chunk_ids."""
        query_embedding = self.model.encode([query]).tolist()
        result = self.collection.query(query_embeddings=query_embedding, n_results=top_k)
        return result["ids"][0]

    def _bm25_search(self, query: str, top_k: int) -> list[str]:
        """Returns a ranked list of chunk_ids."""
        tokenized_query = _tokenize(query)
        scores = self.bm25.get_scores(tokenized_query)
        ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [self.bm25_chunks[i]["chunk_id"] for i in ranked_indices]

    def retrieve(self, query: str, top_k: int = 8, candidate_pool: int = 20) -> list[dict]:
        """
        Runs both searches over a wider candidate_pool, fuses via RRF,
        returns the top_k fused chunks with an added '_rrf_score' field.
        """
        dense_ids = self._dense_search(query, candidate_pool)
        bm25_ids = self._bm25_search(query, candidate_pool)

        rrf_scores: dict[str, float] = {}
        for rank, chunk_id in enumerate(dense_ids):
            rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0) + 1 / (RRF_K + rank + 1)
        for rank, chunk_id in enumerate(bm25_ids):
            rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0) + 1 / (RRF_K + rank + 1)

        ranked_ids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)[:top_k]

        return [{**self.chunk_by_id[cid], "_rrf_score": rrf_scores[cid]} for cid in ranked_ids]


_retriever_instance: HybridRetriever | None = None


def get_retriever() -> HybridRetriever:
    global _retriever_instance
    if _retriever_instance is None:
        _retriever_instance = HybridRetriever()
    return _retriever_instance



if __name__ == "__main__":
    retriever = HybridRetriever()

    query = "eviction without notice"
    print(f"\nHybrid results for: {query!r}\n")
    for r in retriever.retrieve(query, top_k=5):
        print(f"rrf={r['_rrf_score']:.4f}  {r['act_name']} - Section {r['section_number']} - {r['section_title']}")