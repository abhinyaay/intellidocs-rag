"""Local CPU embeddings via fastembed (ONNX runtime).

Deliberately key-free: the whole stack has to run for anyone who clones the
repo. The model is downloaded once (~130 MB) and cached on a volume.

If fastembed cannot be loaded at all -- a slim CI image, say -- we fall back to
a hashed bag-of-words projection. It is a poor embedder but a deterministic
one, so tests and the offline demo still behave.
"""
from __future__ import annotations

import hashlib
import logging
import math
import re
import threading

from .config import get_settings

log = logging.getLogger(__name__)

_lock = threading.Lock()
_model = None
_backend = "uninitialised"
_WORD = re.compile(r"[a-z0-9']+")


def _load() -> None:
    global _model, _backend
    if _backend != "uninitialised":
        return
    settings = get_settings()
    try:
        from fastembed import TextEmbedding

        _model = TextEmbedding(model_name=settings.embedding_model)
        _backend = "fastembed"
        log.info("embeddings: fastembed %s", settings.embedding_model)
    except Exception as exc:
        _model = None
        _backend = "hashed"
        log.warning("embeddings: falling back to hashed projection (%s)", exc)


def backend() -> str:
    with _lock:
        _load()
    return _backend


def _hashed(text: str, dim: int) -> list[float]:
    vector = [0.0] * dim
    tokens = _WORD.findall(text.lower())
    for token in tokens:
        digest = hashlib.sha1(token.encode()).digest()
        index = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if digest[4] % 2 else -1.0
        vector[index] += sign
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def embed(texts: list[str]) -> list[list[float]]:
    """Embed a batch. Order is preserved."""
    if not texts:
        return []
    settings = get_settings()
    with _lock:
        _load()
        if _backend == "fastembed" and _model is not None:
            return [list(map(float, vector)) for vector in _model.embed(texts)]
    return [_hashed(text, settings.embedding_dim) for text in texts]


def embed_one(text: str) -> list[float]:
    return embed([text])[0]
