---
title: ICT Legal Rights Assistant
emoji: ⚖️
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---



# ICT Legal Rights Chatbot

A RAG chatbot answering contract, consumer protection, tenancy, and
employment law questions scoped strictly to Islamabad Capital Territory
(ICT), Pakistan, grounded only in statute text — no case law, no
nationwide coverage. Built as a CV portfolio piece demonstrating real
RAG engineering (hybrid retrieval, reranking, structured citations,
scope classification), not a toy demo or an enterprise system.

Full architecture, reasoning, and evaluation methodology: see the
project handoff document (kept outside this repo).

## Current status: Phase 2, Step 9 done — full pipeline wired end-to-end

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
      ms-marco-MiniLM-L-6-v2, sigmoid-scaled scores. `RERANK_SCORE_THRESHOLD`
      is still an untuned placeholder (0.0) pending Step 12's eval set —
      the decline-on-low-score mechanism is wired in Step 9 but currently
      a no-op until that threshold is real.
- [x] Step 7: decomposition + scope check (`backend/app/services/decompose.py`) —
      single Groq call, `openai/gpt-oss-120b`. `overall_scope` (including
      the `mixed` case) is computed deterministically in Python from
      per-sub-question labels, not self-reported by the model.
- [x] Step 8: generation + structured citations (`backend/app/services/generation.py`) —
      single Groq call per sub-question (answer + cited chunk_ids
      together, per the handoff's 2-call cost design). Citations are
      always rendered from stored chunk metadata, never model-written text.
- [x] Step 9: `/api/chat` fully wired (`backend/app/api/routes.py`) —
      per-sub-question routing (scope check → threshold check →
      generate), citation dedup across sub-questions, multi-part
      answers labeled by sub-question text for readability, and
      failure handling: a decompose-layer failure returns HTTP 502;
      a generation-layer failure for one sub-question degrades to a
      fallback note for that part only, without failing the rest of
      the response. All four scenarios (happy path, mixed scope,
      hard failure, partial failure) tested with real output.
- [ ] Step 10: frontend
- [ ] Step 11: remaining edge-case/error states — note: request-level
      failure handling (Groq call failures) is done as part of Step 9
      above; what's left here is input-side edge cases (empty/garbage
      messages, rate limiting, etc.), not yet addressed.
- [ ] Step 12: evaluation set (30–50 labeled questions) + threshold tuning —
      this is also what determines the real `RERANK_SCORE_THRESHOLD`
      value referenced under Step 6 above.
- [ ] Step 13: deployment — backend containerized and verified locally
      via Docker (see SOURCES.md for full evidence: models baked into
      the image at build time, zero runtime network dependency
      confirmed via `docker run --network none`, Chroma index baked
      in, CPU-only torch). Live hosting NOT deployed: as of mid-2026,
      major free-tier platforms (Hugging Face Spaces, Fly.io) removed
      or restricted free compute for Docker/persistent-API workloads
      during this project's build (confirmed directly, not assumed —
      see SOURCES.md). Remaining free options (e.g. Render) offer
      512MB RAM, insufficient for this stack's embedding model +
      reranker + vector index. Rather than compromise the architecture
      to fit a shrinking free-tier landscape, or pay for hosting
      (breaking this project's explicit free-tier constraint), the
      backend is fully built, containerized, and evidenced as
      deployment-ready -- live hosting is deferred pending a viable
      free platform, not left silently unfinished.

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