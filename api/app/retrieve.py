"""Hybrid retrieval: pgvector ANN for meaning, Postgres full-text for exact
wording, merged with reciprocal rank fusion.

Contract questions need both. "What is the notice period?" is a semantic
match; "clause 11.4" and "Net 45" are lexical ones that a pure embedding
search quietly misses.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from .config import get_settings
from .embeddings import embed_one

RRF_K = 60


@dataclass
class Hit:
    chunk_id: str
    document_id: str
    document_title: str
    filename: str
    page: int
    char_start: int
    char_end: int
    section: str | None
    text: str
    #: Fused reciprocal rank, normalised to 0..1. Good for ORDERING and
    #: useless as a confidence: it is a function of rank alone, so the best
    #: of a bad set scores exactly as high as the best of a good one.
    score: float
    #: Raw cosine similarity against the question. This is the one that can
    #: say "nothing here is close", so this is the one abstention reads.
    similarity: float = 0.0
    vector_rank: int | None = None
    keyword_rank: int | None = None


_SELECT = """
    SELECT c.id::text          AS chunk_id,
           d.id::text          AS document_id,
           d.title             AS document_title,
           d.filename          AS filename,
           c.page              AS page,
           c.char_start        AS char_start,
           c.char_end          AS char_end,
           c.section           AS section,
           c.text              AS text,
           {score}             AS score,
           1 - (c.embedding <=> CAST(:vec AS vector)) AS similarity
    FROM chunks c
    JOIN documents d ON d.id = c.document_id
"""


def _vector_search(db: Session, vector, limit: int) -> list[dict]:
    query = sql(
        _SELECT.format(score="1 - (c.embedding <=> CAST(:vec AS vector))")
        + " ORDER BY c.embedding <=> CAST(:vec AS vector) LIMIT :limit"
    )
    rows = db.execute(query, {"vec": str(vector), "limit": limit}).mappings().all()
    return [dict(row) for row in rows]


def _keyword_search(db: Session, question: str, vector, limit: int) -> list[dict]:
    """Lexical hits, carrying their real cosine similarity too.

    A chunk found only by full-text search still needs an honest similarity,
    or a keyword hit on a stray token walks straight past the abstention
    floor with no evidence behind it.
    """
    query = sql(
        _SELECT.format(
            score="ts_rank(to_tsvector('english', c.text), websearch_to_tsquery('english', :q))"
        )
        + """
        WHERE to_tsvector('english', c.text) @@ websearch_to_tsquery('english', :q)
        ORDER BY score DESC
        LIMIT :limit
        """
    )
    rows = db.execute(
        query, {"q": question, "vec": str(vector), "limit": limit}
    ).mappings().all()
    return [dict(row) for row in rows]


def search(db: Session, question: str, top_k: int | None = None) -> list[Hit]:
    settings = get_settings()
    top_k = top_k or settings.top_k
    pool = max(top_k * 3, 12)

    vector = embed_one(question)
    vector_rows = _vector_search(db, vector, pool)
    keyword_rows = _keyword_search(db, question, vector, pool)

    merged: dict[str, dict] = {}
    fused: dict[str, float] = {}
    vector_rank: dict[str, int] = {}
    keyword_rank: dict[str, int] = {}

    for rank, row in enumerate(vector_rows, start=1):
        key = row["chunk_id"]
        merged[key] = row
        vector_rank[key] = rank
        fused[key] = fused.get(key, 0.0) + 1.0 / (RRF_K + rank)

    for rank, row in enumerate(keyword_rows, start=1):
        key = row["chunk_id"]
        merged.setdefault(key, row)
        keyword_rank[key] = rank
        fused[key] = fused.get(key, 0.0) + 1.0 / (RRF_K + rank)

    # Map fused scores onto 0..1 so the UI has a stable number to sort and
    # display. NOT a confidence, and nothing thresholds on it: reciprocal rank
    # fusion is a function of rank, so the top hit lands at ~1.0 for every
    # question ever asked. Abstention reads `similarity` instead.
    if fused:
        ceiling = 2.0 / (RRF_K + 1)
        normalised = {key: min(value / ceiling, 1.0) for key, value in fused.items()}
    else:
        normalised = {}

    hits = [
        Hit(
            chunk_id=row["chunk_id"],
            document_id=row["document_id"],
            document_title=row["document_title"],
            filename=row["filename"],
            page=row["page"],
            char_start=row["char_start"],
            char_end=row["char_end"],
            section=row["section"],
            text=row["text"],
            score=round(normalised.get(key, 0.0), 4),
            similarity=round(float(row["similarity"]), 4),
            vector_rank=vector_rank.get(key),
            keyword_rank=keyword_rank.get(key),
        )
        for key, row in merged.items()
    ]
    hits.sort(key=lambda hit: hit.score, reverse=True)

    # One passage per page at most: three overlapping chunks from the same page
    # crowd out the second document that actually held the other half.
    deduped: list[Hit] = []
    seen_pages: set[tuple[str, int]] = set()
    for hit in hits:
        marker = (hit.document_id, hit.page)
        if marker in seen_pages:
            continue
        seen_pages.add(marker)
        deduped.append(hit)
        if len(deduped) >= top_k:
            break
    return deduped
