"""The hashed fallback has to behave like an embedder, or offline runs break."""
import math

from app.embeddings import _hashed


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def test_vectors_are_unit_length():
    vector = _hashed("invoices are payable net 45 days", 384)
    assert math.isclose(math.sqrt(sum(v * v for v in vector)), 1.0, rel_tol=1e-6)


def test_identical_text_embeds_identically():
    assert _hashed("notice period", 384) == _hashed("notice period", 384)


def test_shared_wording_scores_above_unrelated_wording():
    query = _hashed("termination notice period thirty days", 384)
    close = _hashed("either party may terminate on thirty days written notice", 384)
    far = _hashed("lubricate the idler bearings with lithium grease", 384)
    assert _cosine(query, close) > _cosine(query, far)


def test_empty_text_is_handled():
    assert _hashed("", 384) == [0.0] * 384
