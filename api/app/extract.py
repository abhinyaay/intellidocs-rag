"""Turn an uploaded file into per-page text.

PDFs are read with pypdf first. Any page that comes back with almost no text
is assumed to be a scan and is rasterised and passed through Tesseract. That
mix is normal in the wild: a signed contract is usually a born-digital
document with two scanned signature pages stapled to the end.
"""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass

from pypdf import PdfReader

from .config import get_settings

log = logging.getLogger(__name__)


@dataclass
class Page:
    number: int  # 1-based, as a human would cite it
    text: str
    source: str  # "text" | "ocr"


@dataclass
class Extraction:
    pages: list[Page]

    @property
    def mode(self) -> str:
        sources = {p.source for p in self.pages}
        if sources == {"ocr"}:
            return "ocr"
        if "ocr" in sources:
            return "mixed"
        return "text"

    @property
    def char_count(self) -> int:
        return sum(len(p.text) for p in self.pages)


def _ocr_page(data: bytes, page_number: int) -> str:
    """Rasterise one PDF page and OCR it. Returns "" if OCR is unavailable."""
    try:
        import pytesseract
        from pdf2image import convert_from_bytes
    except Exception as exc:  # pragma: no cover - import guard
        log.warning("OCR libraries unavailable: %s", exc)
        return ""

    try:
        images = convert_from_bytes(
            data, dpi=200, first_page=page_number, last_page=page_number
        )
        if not images:
            return ""
        return pytesseract.image_to_string(images[0]).strip()
    except Exception as exc:
        log.warning("OCR failed on page %s: %s", page_number, exc)
        return ""


def extract_pdf(data: bytes) -> Extraction:
    settings = get_settings()
    reader = PdfReader(io.BytesIO(data))
    pages: list[Page] = []

    for index, raw_page in enumerate(reader.pages, start=1):
        try:
            text = (raw_page.extract_text() or "").strip()
        except Exception as exc:
            log.warning("text extraction failed on page %s: %s", index, exc)
            text = ""

        source = "text"
        if len(text) < settings.ocr_min_chars:
            ocr_text = _ocr_page(data, index)
            if len(ocr_text) > len(text):
                text, source = ocr_text, "ocr"

        pages.append(Page(number=index, text=_normalise(text), source=source))

    return Extraction(pages=pages)


def extract_text_file(data: bytes) -> Extraction:
    """Plain text and Markdown: paginate at ~3000 characters on paragraph
    boundaries so citations still carry a usable page number."""
    text = _normalise(data.decode("utf-8", errors="replace"))
    if not text:
        return Extraction(pages=[Page(number=1, text="", source="text")])

    pages: list[Page] = []
    budget = 3000
    buffer: list[str] = []
    size = 0
    for paragraph in text.split("\n\n"):
        if size + len(paragraph) > budget and buffer:
            pages.append(Page(number=len(pages) + 1, text="\n\n".join(buffer), source="text"))
            buffer, size = [], 0
        buffer.append(paragraph)
        size += len(paragraph) + 2
    if buffer:
        pages.append(Page(number=len(pages) + 1, text="\n\n".join(buffer), source="text"))
    return Extraction(pages=pages)


def extract(filename: str, data: bytes) -> Extraction:
    lowered = filename.lower()
    if lowered.endswith(".pdf"):
        return extract_pdf(data)
    if lowered.endswith((".txt", ".md", ".markdown")):
        return extract_text_file(data)
    raise ValueError(f"unsupported file type: {filename}")


def _normalise(text: str) -> str:
    """Collapse the whitespace noise PDF extraction leaves behind, without
    destroying the paragraph breaks that chunking relies on."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    out: list[str] = []
    blank = 0
    for line in lines:
        if line.strip():
            out.append(" ".join(line.split()))
            blank = 0
        else:
            blank += 1
            if blank == 1:
                out.append("")
    return "\n".join(out).strip()
