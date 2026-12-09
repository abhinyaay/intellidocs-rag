from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select

from .config import get_settings
from .db import SessionLocal, init_db
from .embeddings import backend as embedding_backend
from .models import Chunk, Document
from .routers import ask, documents

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="IntelliDocs",
    version="1.0.0",
    description="Ask questions of a folder of documents and get the exact passage back.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(ask.router)


@app.get("/health")
def health() -> dict:
    settings = get_settings()
    with SessionLocal() as db:
        document_count = db.scalar(select(func.count(Document.id))) or 0
        chunk_count = db.scalar(select(func.count(Chunk.id))) or 0
    return {
        "status": "ok",
        "documents": document_count,
        "chunks": chunk_count,
        "answer_engine": "claude" if settings.llm_enabled else "extractive (no API key set)",
        "embeddings": embedding_backend(),
        "model": settings.anthropic_model if settings.llm_enabled else None,
    }
