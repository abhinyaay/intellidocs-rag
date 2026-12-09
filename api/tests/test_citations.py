"""The model is not trusted to cite honestly; markers are verified."""
from app.llm import Passage, _extractive, _validate_markers

PASSAGES = [
    Passage(index=1, document_title="Master Services Agreement", page=1,
            text="3.3 Invoices are payable Net 45 days from the date of receipt."),
    Passage(index=2, document_title="Master Services Agreement", page=3,
            text="11.1 Either party may terminate this Agreement for convenience on "
                 "thirty (30) days' written notice."),
]


def test_marker_pointing_at_a_passage_we_never_sent_is_stripped():
    answer = "Payment is Net 45 [1]. Termination needs 30 days [2]. Fees rise yearly [7]."
    cleaned, used = _validate_markers(answer, PASSAGES)
    assert "[7]" not in cleaned
    assert used == [1, 2]


def test_valid_markers_survive_untouched():
    cleaned, used = _validate_markers("Net 45 [1].", PASSAGES)
    assert cleaned == "Net 45 [1]."
    assert used == [1]


def test_repeated_marker_is_counted_once():
    _, used = _validate_markers("A [1]. B [1]. C [2].", PASSAGES)
    assert used == [1, 2]


def test_extractive_answer_only_ever_quotes_the_source():
    composed = _extractive("What are the payment terms?", PASSAGES)
    assert composed.engine == "extractive"
    assert "Net 45" in composed.answer
    assert composed.cited_indices
    # Every cited index must be one we actually supplied.
    assert set(composed.cited_indices) <= {p.index for p in PASSAGES}


def test_extractive_declines_when_there_is_nothing_to_quote():
    composed = _extractive("anything?", [])
    assert composed.cited_indices == []
    assert "Nothing in the indexed documents" in composed.answer
