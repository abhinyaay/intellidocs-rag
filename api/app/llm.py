"""Answer writing: Claude when a key is present, extractive when it is not.

Both engines are bound by the same rule -- every sentence of the answer must
trace to a retrieved passage. The Claude path enforces it by validating the
citation markers it returns and dropping any that point at a passage it was
not given. The extractive path enforces it structurally, because it only ever
quotes.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from .config import get_settings

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You answer questions about a specific set of documents.

Rules you must follow:
1. Use ONLY the numbered passages provided. Never use outside knowledge.
2. Put a citation marker like [1] or [2][4] immediately after every claim,
   naming the passage the claim came from.
3. If the passages do not answer the question, say exactly what is missing.
   Do not guess, and do not fill the gap from general knowledge.
4. Be concise: three sentences unless the question needs a list.
5. Quote the document's own wording for figures, dates, names and defined
   terms rather than paraphrasing them."""

_MARKER = re.compile(r"\[(\d{1,2})\]")


@dataclass
class Passage:
    index: int  # 1-based, as shown to the model and the user
    document_title: str
    page: int
    text: str


@dataclass
class Composed:
    answer: str
    engine: str
    cited_indices: list[int]


def _format_passages(passages: list[Passage]) -> str:
    return "\n\n".join(
        f"[{p.index}] {p.document_title} — page {p.page}\n{p.text}" for p in passages
    )


def _validate_markers(answer: str, passages: list[Passage]) -> tuple[str, list[int]]:
    """Strip markers that point at passages we never supplied."""
    valid = {p.index for p in passages}
    used: list[int] = []

    def replace(match: re.Match[str]) -> str:
        number = int(match.group(1))
        if number in valid:
            if number not in used:
                used.append(number)
            return match.group(0)
        log.warning("dropping hallucinated citation marker [%s]", number)
        return ""

    cleaned = _MARKER.sub(replace, answer)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()
    return cleaned, used


def _claude(question: str, passages: list[Passage]) -> Composed | None:
    settings = get_settings()
    try:
        from anthropic import Anthropic

        client = Anthropic(api_key=settings.anthropic_api_key)
        message = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=900,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": (
                        f"Passages:\n\n{_format_passages(passages)}\n\n"
                        f"Question: {question}"
                    ),
                }
            ],
        )
        text = "".join(
            block.text for block in message.content if getattr(block, "type", "") == "text"
        ).strip()
        if not text:
            return None
        cleaned, used = _validate_markers(text, passages)
        return Composed(answer=cleaned, engine="claude", cited_indices=used)
    except Exception as exc:
        log.warning("Claude call failed, using extractive engine: %s", exc)
        return None


_STOPWORDS = {
    "a","an","and","any","are","as","at","be","but","by","can","do","does","for","from",
    "has","have","how","i","if","in","is","it","its","many","may","must","not","of","on",
    "or","our","shall","that","the","their","them","there","these","this","to","we","what",
    "when","where","which","who","will","with","within","would","you","your",
}


def _keywords(text: str) -> set[str]:
    words = re.findall(r"[A-Za-z][A-Za-z'-]+|\d+", text.lower())
    return {w for w in words if w not in _STOPWORDS and len(w) > 2}


def _best_sentences(passage: Passage, wanted: set[str], limit: int = 2) -> list[str]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", passage.text) if s.strip()]
    if not sentences:
        return []
    scored = [
        (len(_keywords(sentence) & wanted) / (1 + 0.02 * len(sentence)), sentence)
        for sentence in sentences
    ]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    picked = [sentence for score, sentence in scored[:limit] if score > 0]
    return picked or sentences[:1]


def _extractive(question: str, passages: list[Passage]) -> Composed:
    """Build the answer out of the documents' own sentences.

    Not as fluent as a model, entirely faithful, and free.
    """
    wanted = _keywords(question)
    parts: list[str] = []
    used: list[int] = []

    for passage in passages[:3]:
        sentences = _best_sentences(passage, wanted)
        if not sentences:
            continue
        quote = " ".join(sentences)
        if len(quote) > 400:
            quote = quote[:397].rsplit(" ", 1)[0] + "..."
        parts.append(
            f'{passage.document_title} (page {passage.page}) states: "{quote}" [{passage.index}]'
        )
        used.append(passage.index)

    if not parts:
        return Composed(
            answer=(
                "Nothing in the indexed documents answers that. Try rephrasing, "
                "or upload the document that would cover it."
            ),
            engine="extractive",
            cited_indices=[],
        )

    return Composed(answer=" ".join(parts), engine="extractive", cited_indices=used)


def compose(question: str, passages: list[Passage]) -> Composed:
    settings = get_settings()
    if settings.llm_enabled:
        result = _claude(question, passages)
        if result is not None:
            return result
    return _extractive(question, passages)
