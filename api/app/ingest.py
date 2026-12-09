"""Upload -> pages -> chunks -> embeddings -> rows."""
from __future__ import annotations

import hashlib
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from .chunking import chunk_page
from .config import get_settings
from .embeddings import embed
from .extract import extract
from .models import Chunk, Document

log = logging.getLogger(__name__)
EMBED_BATCH = 64


class DuplicateDocument(Exception):
    def __init__(self, document: Document) -> None:
        self.document = document
        super().__init__(f"already indexed as {document.filename}")


def ingest_file(db: Session, filename: str, data: bytes, title: str | None = None) -> Document:
    settings = get_settings()
    digest = hashlib.sha256(data).hexdigest()

    existing = db.scalar(select(Document).where(Document.content_sha256 == digest))
    if existing is not None:
        raise DuplicateDocument(existing)

    document = Document(
        filename=filename,
        title=title or _title_from_filename(filename),
        content_sha256=digest,
        status="processing",
    )
    db.add(document)
    db.flush()

    try:
        extraction = extract(filename, data)
        document.page_count = len(extraction.pages)
        document.extraction = extraction.mode
        document.meta = {
            "bytes": len(data),
            "characters": extraction.char_count,
            "ocr_pages": [p.number for p in extraction.pages if p.source == "ocr"],
        }

        pending: list[Chunk] = []
        texts: list[str] = []
        ordinal = 0

        for page in extraction.pages:
            for piece in chunk_page(
                page.text,
                max_tokens=settings.chunk_tokens,
                overlap_tokens=settings.chunk_overlap,
            ):
                pending.append(
                    Chunk(
                        document_id=document.id,
                        ordinal=ordinal,
                        page=page.number,
                        char_start=piece.char_start,
                        char_end=piece.char_end,
                        text=piece.text,
                        section=piece.section,
                        embedding=[],
                    )
                )
                texts.append(_embedding_input(document.title, page.number, piece.section, piece.text))
                ordinal += 1

        if not pending:
            document.status = "empty"
            document.error = "no readable text found (is the scan legible?)"
            db.commit()
            return document

        for start in range(0, len(texts), EMBED_BATCH):
            batch = texts[start : start + EMBED_BATCH]
            for chunk, vector in zip(pending[start : start + EMBED_BATCH], embed(batch)):
                chunk.embedding = vector

        db.add_all(pending)
        document.status = "ready"
        db.commit()
        log.info("indexed %s: %s pages, %s chunks", filename, document.page_count, len(pending))
        return document
    except Exception as exc:
        db.rollback()
        document = db.get(Document, document.id) or document
        document.status = "failed"
        document.error = str(exc)[:1000]
        db.commit()
        raise


def _embedding_input(title: str, page: int, section: str | None, body: str) -> str:
    """Prefix each chunk with its breadcrumb. A clause that reads "30 days'
    written notice" is ambiguous alone and unambiguous under its heading."""
    head = f"{title} | page {page}"
    if section:
        head += f" | {section}"
    return f"{head}\n{body}"


def _title_from_filename(filename: str) -> str:
    stem = filename.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return stem.replace("_", " ").replace("-", " ").strip().title() or filename
