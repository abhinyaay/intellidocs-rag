"""Sentence-aware chunking that keeps the offsets of every chunk.

Offsets are the whole point. A citation that cannot be resolved back to a
character range in the source page is not a citation, it is a footnote the
model invented.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# Rough token estimate: English runs about four characters per token, which is
# close enough for sizing chunks and avoids shipping a tokeniser.
CHARS_PER_TOKEN = 4

_SENTENCE_END = re.compile(r"(?<=[.!?;:])\s+|\n{2,}")
# Headings are either a numbered clause title ("3. FEES AND PAYMENT") or an
# all-caps line ("SECTION 4 - REMOTE WORK"). Requiring no interior full stop
# keeps ordinary numbered sentences out.
_HEADING = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?\s+[A-Z][^.]{2,70}"
    r"|[A-Z][A-Z0-9 \-\u2013\u2014&/()',.]{5,70})$"
)


@dataclass
class TextChunk:
    text: str
    char_start: int
    char_end: int
    section: str | None = None


def _split_sentences(text: str) -> list[tuple[int, int]]:
    """Return (start, end) spans for every sentence-ish unit."""
    spans: list[tuple[int, int]] = []
    cursor = 0
    for match in _SENTENCE_END.finditer(text):
        end = match.start()
        if end > cursor:
            spans.append((cursor, end))
        cursor = match.end()
    if cursor < len(text):
        spans.append((cursor, len(text)))
    return [(s, e) for s, e in spans if text[s:e].strip()]


def _nearest_heading(text: str, position: int) -> str | None:
    """The last heading-looking line above `position`, used as a breadcrumb."""
    heading: str | None = None
    offset = 0
    for line in text[:position].split("\n"):
        stripped = line.strip()
        if stripped and _HEADING.match(stripped):
            heading = stripped
        offset += len(line) + 1
    return heading


def chunk_page(
    text: str,
    *,
    max_tokens: int = 320,
    overlap_tokens: int = 60,
) -> list[TextChunk]:
    if not text.strip():
        return []

    max_chars = max_tokens * CHARS_PER_TOKEN
    overlap_chars = overlap_tokens * CHARS_PER_TOKEN
    sentences = _split_sentences(text)
    if not sentences:
        return []

    chunks: list[TextChunk] = []
    window: list[tuple[int, int]] = []

    def flush() -> None:
        if not window:
            return
        start, end = window[0][0], window[-1][1]
        body = text[start:end].strip()
        if body:
            chunks.append(
                TextChunk(
                    text=body,
                    char_start=start,
                    char_end=end,
                    section=_nearest_heading(text, start),
                )
            )

    for span in sentences:
        projected = span[1] - (window[0][0] if window else span[0])
        if window and projected > max_chars:
            flush()
            # Re-seed the next window with the tail of this one so a fact that
            # straddles a boundary is still retrievable.
            kept: list[tuple[int, int]] = []
            carried = 0
            for prev in reversed(window):
                carried += prev[1] - prev[0]
                kept.insert(0, prev)
                if carried >= overlap_chars:
                    break
            window = kept
        window.append(span)

    flush()

    # A single sentence longer than the budget (tables, address blocks) still
    # has to be split, or it will never be embedded.
    final: list[TextChunk] = []
    for chunk in chunks:
        if len(chunk.text) <= max_chars * 1.5:
            final.append(chunk)
            continue
        cursor = chunk.char_start
        while cursor < chunk.char_end:
            end = min(cursor + max_chars, chunk.char_end)
            body = text[cursor:end].strip()
            if body:
                final.append(
                    TextChunk(
                        text=body,
                        char_start=cursor,
                        char_end=end,
                        section=chunk.section,
                    )
                )
            cursor = end
    return final
