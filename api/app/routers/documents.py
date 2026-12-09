from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..ingest import DuplicateDocument, ingest_file
from ..models import Chunk, Document
from ..schemas import DocumentOut

router = APIRouter(prefix="/documents", tags=["documents"])

MAX_BYTES = 40 * 1024 * 1024


def _serialise(document: Document, chunk_count: int) -> DocumentOut:
    return DocumentOut(
        id=str(document.id),
        filename=document.filename,
        title=document.title,
        page_count=document.page_count,
        chunk_count=chunk_count,
        extraction=document.extraction,
        status=document.status,
        error=document.error,
        meta=document.meta or {},
        created_at=document.created_at.isoformat(),
    )


@router.get("", response_model=list[DocumentOut])
def list_documents(db: Session = Depends(get_db)) -> list[DocumentOut]:
    counts = dict(
        db.execute(select(Chunk.document_id, func.count(Chunk.id)).group_by(Chunk.document_id)).all()
    )
    documents = db.scalars(select(Document).order_by(Document.created_at.desc())).all()
    return [_serialise(doc, counts.get(doc.id, 0)) for doc in documents]


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: UploadFile = File(...), db: Session = Depends(get_db)
) -> DocumentOut:
    data = await file.read()
    if not data:
        raise HTTPException(400, "empty file")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"file larger than {MAX_BYTES // (1024 * 1024)} MB")

    try:
        document = ingest_file(db, file.filename or "upload", data)
    except DuplicateDocument as exc:
        raise HTTPException(
            409, f"identical content already indexed as '{exc.document.filename}'"
        ) from exc
    except ValueError as exc:
        raise HTTPException(415, str(exc)) from exc
    except Exception as exc:  # pragma: no cover - surfaced to the UI
        raise HTTPException(500, f"indexing failed: {exc}") from exc

    chunk_count = db.scalar(
        select(func.count(Chunk.id)).where(Chunk.document_id == document.id)
    )
    return _serialise(document, chunk_count or 0)


@router.get("/{document_id}/page/{page}")
def read_page(document_id: str, page: int, db: Session = Depends(get_db)) -> dict:
    """Return a page as a list of its chunks, so the UI can highlight the
    cited range inside its real surroundings."""
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "document not found")

    chunks = db.scalars(
        select(Chunk)
        .where(Chunk.document_id == document.id, Chunk.page == page)
        .order_by(Chunk.char_start)
    ).all()
    return {
        "document_id": str(document.id),
        "title": document.title,
        "page": page,
        "page_count": document.page_count,
        "chunks": [
            {
                "chunk_id": str(chunk.id),
                "char_start": chunk.char_start,
                "char_end": chunk.char_end,
                "section": chunk.section,
                "text": chunk.text,
            }
            for chunk in chunks
        ],
    }


# response_class is not decoration. FastAPI builds a response field from the
# return annotation, and a 204 that declares a body fails an assertion at
# import time — so this one line is the difference between the API starting
# and the whole process dying on `from .routers import documents`.
@router.delete("/{document_id}", status_code=204, response_class=Response)
def delete_document(document_id: str, db: Session = Depends(get_db)) -> Response:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "document not found")
    db.execute(delete(Document).where(Document.id == document.id))
    db.commit()
    return Response(status_code=204)
