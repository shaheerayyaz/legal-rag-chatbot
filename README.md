# ICT Legal Rights Assistant

A RAG-based legal chatbot for Islamabad Capital Territory (ICT), Pakistan law — contract basics, consumer protection, tenancy/rental rights, and employment basics, grounded strictly in statute text with no case law and no nationwide coverage.

Built end-to-end without LangChain or any RAG framework: custom hybrid retrieval (BM25 + dense fusion via RRF), cross-encoder reranking, structured-output citation extraction, LLM-based scope classification, and a 56-question labeled evaluation set with measured, documented findings — not "tuned until it felt right." Every claim in this repo is backed by real, reproducible evidence; `data/SOURCES.md` is the full engineering log, including the mistakes found and fixed along the way.

**[Watch a working demo](https://www.loom.com/share/ec7347b847e8479784f203827b2d3aba)**

Full architecture and design reasoning: see the project handoff document (kept outside this repo).

## Status: fully built and evaluated (Steps 1–12 complete, Step 13 partial — see below)

- [x] Phase 1: data collection — all 7 source Acts verified and
      downloaded. See `data/SOURCES.md` for the full verification
      record, including two laws explicitly excluded from scope.
- [x] Step 1: project scaffolding
- [x] Step 2: chunking (`backend/app/services/chunking.py`) — 620
      chunks across 7 Acts, zero duplicate chunk_ids. Section-title
      metadata extraction fixed for multi-Unicode-dash headings and
      raw PDF line-wrap artifacts (see `data/SOURCES.md`).
- [x] Step 3: embeddings + Chroma index (`backend/app/services/embeddings.py`)
- [x] Step 4: BM25 index
- [x] Step 5: hybrid retrieval + RRF (`backend/app/services/retrieval.py`)
- [x] Step 6: reranking (`backend/app/services/reranker.py`) — cross-encoder
      ms-marco-MiniLM-L-6-v2, sigmoid-scaled scores.
- [x] Step 7: decomposition + scope check (`backend/app/services/decompose.py`) —
      single Groq call, `openai/gpt-oss-120b`. `overall_scope` (including
      the `mixed` case) is computed deterministically in Python from
      per-sub-question labels, not self-reported by the model.
- [x] Step 8: generation + structured citations (`backend/app/services/generation.py`) —
      single Groq call per sub-question (answer + cited chunk_ids
      together). Citations are always rendered from stored chunk
      metadata, never model-written text. System prompt hardened
      against confident-but-ungrounded answers and prompt injection,
      based on real failures found during evaluation (see Step 12).
- [x] Step 9: `/api/chat` fully wired (`backend/app/api/routes.py`) —
      per-sub-question routing (scope check → threshold check →
      generate), citation dedup, multi-part answers labeled by
      sub-question, and graceful failure handling at both the
      decompose and generation layers.
- [x] Step 10: frontend (`frontend/`) — React + Vite + Tailwind. Shows
      the RAG mechanics directly: citation chips, scope badges, and
      per-sub-question answer/decline breakdown for compound questions.
- [x] Step 11: edge cases — whitespace/empty input, non-English
      detection, sub-question count capping, prompt injection
      resistance (tested against both the scope-classification and
      generation layers), rate-limit-specific error messaging.
- [x] Step 12: 56-question labeled evaluation set across retrieval,
      scope classification, and end-to-end answer correctness. Found
      and fixed two real honesty failures in generation (confidently
      answering from tangentially-related text instead of declining);
      found and documented three retrieval limitations that proved
      unfixable with available parameters; found that a single
      rerank-score threshold cannot reliably separate correct-but-
      uncertain from wrong-but-plausible answers. Full results and
      reasoning in `data/SOURCES.md`.
- [x] Step 13 (partial): backend fully containerized via Docker —
      both ML models and the Chroma index baked into the image at
      build time, verified to need zero network access at runtime
      (`docker run --network none`). **Live hosting not deployed**:
      Hugging Face Spaces and Fly.io both removed/restricted free
      compute for Docker workloads during this project's build;
      remaining free options lack sufficient RAM for this stack.
      Documented in full in `data/SOURCES.md` rather than left silent
      — this is an external platform constraint, not incomplete work.
## Local setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # then fill in GROQ_API_KEY and GROQ_MODEL=openai/gpt-oss-120b
```

Run the API:

```bash
uvicorn app.main:app --reload
```

This loads the embedding model, Chroma index, BM25 index, and
cross-encoder once at startup (via FastAPI's `lifespan`), not per
request — expect a real delay (several seconds to tens of seconds)
before the server is ready to accept requests. Don't remove or bypass
this startup loading; per-request instantiation of these models would
be prohibitively slow.

Health check: `GET http://localhost:8000/api/health`
Chat endpoint: `POST http://localhost:8000/api/chat` — body `{"message": "..."}`

## Data

1. Read `data/SOURCES.md` — it documents exactly which laws are in
   scope, why, two laws that were deliberately excluded (don't re-add
   them without re-reading the reasoning there), and known chunking
   edge cases and open items.
2. The 7 source PDFs, extracted text, and chunked `.jsonl` files
   already exist in `data/raw/` and `data/processed/` — regenerate via
   `python -m app.services.chunking <act_slug>` per Act only if
   `chunking.py` itself changes.
3. `data/index/chroma/` is a persisted Chroma index built once from
   the current chunk data — see the Constraints section below before
   touching it.

## Why this isn't using LangChain / off-the-shelf RAG frameworks

Retrieval logic (hybrid BM25 + dense fusion via RRF, cross-encoder
reranking, structured-output citation extraction) is written by hand
specifically to demonstrate real understanding of RAG mechanics for a
CV audience — that's a deliberate scope decision, not an oversight.

## Constraints (do not violate these when extending)

- Every tool/service in this stack must remain free-tier: Groq
  (generation), HF Spaces (backend hosting), Vercel (frontend hosting),
  ChromaDB (local/embedded, no hosted service), all-mpnet-base-v2 and
  the reranker (both run locally, no paid embedding API).
- Free-tier hosting wipes local disk on restart. The Chroma index is
  built once and committed to the repo — it is never rebuilt on a cold
  start. Do not add logic that rebuilds the index at request time.
- `groq`, `httpx`, and `chromadb` are pinned to exact tested versions
  in `requirements.txt` (currently `groq==1.6.0`, `httpx==0.28.1`,
  `chromadb==0.5.15`). These three share a dependency relationship that
  has already broken once this project (an `httpx`/`groq` version
  mismatch caused a hard crash on every Groq call) — do not loosen any
  of these three pins without re-testing all three together.
- `llama-3.3-70b-versatile` is deprecated on Groq (shuts down
  08/16/26) — the project uses `openai/gpt-oss-120b` instead, confirmed
  to support Strict Mode structured outputs. If migrating models again,
  re-verify structured-output reliability directly (isolated test, not
  assumed from docs) before building anything on top of it.
