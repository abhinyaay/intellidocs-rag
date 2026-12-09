"""Question in, grounded answer with resolvable citations out."""
from __future__ import annotations

import time

from sqlalchemy.orm import Session

from .config import get_settings
from .llm import Passage, compose
from .models import QueryLog
from .retrieve import search


def answer_question(db: Session, question: str, top_k: int | None = None) -> dict:
    settings = get_settings()
    started = time.perf_counter()

    hits = search(db, question, top_k=top_k)
    strong = [hit for hit in hits if hit.score >= settings.min_score]

    if not strong:
        payload = {
            "question": question,
            "answer": (
                "I could not find that in the indexed documents. Nothing matched "
                "closely enough to answer without guessing."
            ),
            "engine": "abstained",
            "citations": [],
            "considered": [_hit_payload(hit, None) for hit in hits[:3]],
            "top_score": hits[0].score if hits else 0.0,
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }
        _log(db, payload)
        return payload

    passages = [
        Passage(
            index=position,
            document_title=hit.document_title,
            page=hit.page,
            text=hit.text,
        )
        for position, hit in enumerate(strong, start=1)
    ]

    composed = compose(question, passages)
    cited = set(composed.cited_indices) or {1}

    payload = {
        "question": question,
        "answer": composed.answer,
        "engine": composed.engine,
        "citations": [
            _hit_payload(hit, position)
            for position, hit in enumerate(strong, start=1)
            if position in cited
        ],
        "considered": [
            _hit_payload(hit, position)
            for position, hit in enumerate(strong, start=1)
            if position not in cited
        ],
        "top_score": strong[0].score,
        "latency_ms": int((time.perf_counter() - started) * 1000),
    }
    _log(db, payload)
    return payload


def _hit_payload(hit, marker: int | None) -> dict:
    return {
        "marker": marker,
        "chunk_id": hit.chunk_id,
        "document_id": hit.document_id,
        "document_title": hit.document_title,
        "filename": hit.filename,
        "page": hit.page,
        "section": hit.section,
        "quote": hit.text,
        "char_start": hit.char_start,
        "char_end": hit.char_end,
        "score": hit.score,
        "matched_by": _matched_by(hit),
    }


def _matched_by(hit) -> str:
    if hit.vector_rank and hit.keyword_rank:
        return "semantic + keyword"
    if hit.keyword_rank:
        return "keyword"
    return "semantic"


def _log(db: Session, payload: dict) -> None:
    db.add(
        QueryLog(
            question=payload["question"],
            answer=payload["answer"],
            engine=payload["engine"],
            top_score=float(payload["top_score"] or 0.0),
            citation_count=len(payload["citations"]),
            latency_ms=payload["latency_ms"],
        )
    )
    db.commit()
