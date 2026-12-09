from __future__ import annotations

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)


class Citation(BaseModel):
    marker: int | None
    chunk_id: str
    document_id: str
    document_title: str
    filename: str
    page: int
    section: str | None
    quote: str
    char_start: int
    char_end: int
    score: float
    similarity: float = 0.0
    matched_by: str


class AskResponse(BaseModel):
    question: str
    answer: str
    engine: str
    #: Which gate stopped it: nothing_close (gate 1, no passage was near
    #: enough) or off_subject (gate 2, passages were near but none mentioned
    #: what was asked). None when an answer was produced.
    abstain_reason: str | None = None
    citations: list[Citation]
    considered: list[Citation]
    top_score: float
    top_similarity: float = 0.0
    latency_ms: int


class DocumentOut(BaseModel):
    id: str
    filename: str
    title: str
    page_count: int
    chunk_count: int
    extraction: str
    status: str
    error: str | None
    meta: dict
    created_at: str
