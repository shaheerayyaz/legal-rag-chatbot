"""
Step 6 -- cross-encoder reranking (ms-marco-MiniLM-L-6-v2, local, free).

Takes the RRF-fused candidate list from Step 5 and scores each
(query, chunk_text) pair jointly with a cross-encoder -- this produces
a far less noisy relevance signal than the bi-encoder cosine similarity
used in dense retrieval, because the model attends to the query and
chunk together instead of comparing two independently-computed vectors.

Scores are passed through sigmoid to map unbounded logits into a
0-1 range, since raw cross-encoder logits aren't comparable across
different queries and would make any future threshold meaningless.

NOTE: this function does NOT apply rerank_score_threshold. That value
is still a placeholder (0.0) until the evaluation set (Step 12) exists.
Filtering/decline logic belongs in the /api/chat route (Step 9), once
a real tuned threshold exists -- not baked in here against a fake one.
"""

import torch
from sentence_transformers import CrossEncoder

RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

_model: CrossEncoder | None = None


def _get_model() -> CrossEncoder:
    global _model
    if _model is None:
        print("Loading cross-encoder reranker model...")
        _model = CrossEncoder(RERANKER_MODEL)
    return _model


def rerank(query: str, candidates: list[dict], top_k: int) -> list[dict]:
    """
    candidates: list of dicts as returned by HybridRetriever.retrieve()
                (chunk_id, act_name, act_slug, section_number,
                section_title, text, is_definitions_section, _rrf_score)
    Returns the top_k candidates, sorted by _rerank_score descending,
    each with an added '_rerank_score' float (0-1, sigmoid-applied).
    Existing keys (including _rrf_score) are preserved, not dropped.
    """
    if not candidates:
        return []

    model = _get_model()
    pairs = [(query, c["text"]) for c in candidates]
    scores = model.predict(pairs, activation_fct=torch.nn.Sigmoid())

    scored = [
        {**c, "_rerank_score": float(score)}
        for c, score in zip(candidates, scores)
    ]
    scored.sort(key=lambda c: c["_rerank_score"], reverse=True)
    return scored[:top_k]