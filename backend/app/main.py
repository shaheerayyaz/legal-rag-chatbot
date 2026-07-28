from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import settings
from app.services import retrieval


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Loading retrieval pipeline (embedding model, Chroma index, BM25 index)...")
    retrieval.get_retriever()
    print("Retrieval pipeline loaded.")
    yield


app = FastAPI(
    title="ICT Legal Rights Chatbot API",
    description="RAG backend answering contract, consumer, tenancy, and employment "
    "law questions scoped to Islamabad Capital Territory statute text only.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/")
def root() -> dict:
    return {"service": "ICT Legal Rights Chatbot API", "status": "scaffolding only — see /api/health"}