"""Question in, grounded answer with resolvable citations out.

Two gates stand between a question and an answer, because one is provably
not enough:

  1. a similarity floor — "is anything in the index close to this?"
  2. a subject check — "does what we found actually mention what was asked?"

Gate 1 alone lets "what is our policy on office pets?" through at 0.644,
above a real question about payment terms at 0.610, because the embedder is
measuring the shape of policy language rather than its subject. See
grounding.py for the measurements.
"""
from __future__ import annotations

import time

from sqlalchemy.orm import Session

from .config import get_settings
from .grounding import grounded
from .llm import Passage, compose
from .models import QueryLog
from .retrieve import search


def answer_question(db: Session, question: str, top_k: int | None = None) -> dict:
    settings = get_settings()
    started = time.perf_counter()

    hits = search(db, question, top_k=top_k)
    strong = [hit for hit in hits if hit.similarity >= settings.min_similarity]

    if not strong:
        payload = {
            "question": question,
            "answer": (
                "I could not find that in the indexed documents. Nothing matched "
                "closely enough to answer without guessing."
            ),
            "engine": "abstained",
            "abstain_reason": "nothing_close",
            "citations": [],
            "considered": [_hit_payload(hit, None) for hit in hits[:3]],
            "top_score": hits[0].score if hits else 0.0,
            "top_similarity": hits[0].similarity if hits else 0.0,
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }
        _log(db, payload)
        return payload

    # Gate 2. Everything retrieved is on-topic by now; the question is whether
    # any single passage is on-subject.
    #
    # Checked per passage, deliberately. Concatenating the whole retrieved set
    # first and searching that was the obvious implementation and it was far
    # too permissive: across a dozen chunks some stray word matches almost
    # anything, and "what is our policy on office pets?" sailed through on the
    # word "office" appearing in an unrelated clause. Evidence for a claim has
    # to be one passage that supports it, not a bag of words assembled from
    # four documents.
    on_subject_hits = [hit for hit in strong if grounded(question, hit.text)[0]]
    if not on_subject_hits:
        payload = {
            "question": question,
            "answer": (
                "The documents do not cover that. I found passages on related "
                "topics, but none of them mention what you asked about, so "
                "answering from them would be guessing."
            ),
            "engine": "abstained",
            "abstain_reason": "off_subject",
            "citations": [],
            "considered": [_hit_payload(hit, None) for hit in strong[:3]],
            "top_score": strong[0].score,
            "top_similarity": strong[0].similarity,
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }
        _log(db, payload)
        return payload

    strong = on_subject_hits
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
        "top_similarity": strong[0].similarity,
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
        "similarity": hit.similarity,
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
