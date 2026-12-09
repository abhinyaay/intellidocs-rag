from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..answer import answer_question
from ..db import get_db
from ..models import QueryLog
from ..schemas import AskRequest, AskResponse

router = APIRouter(tags=["ask"])


@router.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest, db: Session = Depends(get_db)) -> AskResponse:
    result = answer_question(db, payload.question.strip(), top_k=payload.top_k)
    return AskResponse(**result)


@router.get("/history")
def history(limit: int = 25, db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(
        select(QueryLog).order_by(QueryLog.created_at.desc()).limit(min(limit, 100))
    ).all()
    abstentions = db.scalar(
        select(func.count(QueryLog.id)).where(QueryLog.engine == "abstained")
    )
    total = db.scalar(select(func.count(QueryLog.id))) or 0
    return {
        "total": total,
        "abstained": abstentions or 0,
        "items": [
            {
                "question": row.question,
                "answer": row.answer,
                "engine": row.engine,
                "top_score": row.top_score,
                "citation_count": row.citation_count,
                "latency_ms": row.latency_ms,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ],
    }
