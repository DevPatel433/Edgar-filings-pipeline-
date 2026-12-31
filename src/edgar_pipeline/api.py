"""FastAPI service: GET /health, POST /ask."""
from fastapi import FastAPI
from pydantic import BaseModel, Field

from .config import settings
from .embed import get_embedder
from .logging_setup import setup_logging
from .rag import RagService
from .store import Store

setup_logging()
store = Store(settings.db_path)
embedder = get_embedder(settings.embed_model)
rag = RagService(store, embedder)

app = FastAPI(title="EDGAR filings RAG", version="0.1.0")


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    k: int = Field(default=5, ge=1, le=20)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "chunks": store.count(), "embedder": embedder.name}


@app.post("/ask")
def ask(req: AskRequest) -> dict:
    return rag.ask(req.question, k=req.k)
