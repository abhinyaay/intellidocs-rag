"""Chunk offsets are load-bearing: if they drift, every citation lies."""
from app.chunking import chunk_page

PAGE = (
    "3. FEES AND PAYMENT\n"
    "3.1 Client shall pay the fees set out in each Statement of Work. "
    "3.2 Supplier invoices monthly in arrears. "
    "3.3 Invoices are payable Net 45 days from the date of receipt. "
    "3.4 Undisputed amounts outstanding more than fifteen days past due accrue "
    "interest at 1.0% per month.\n\n"
    "4. RATE INCREASES\n"
    "4.1 Supplier may increase rates no more than once in any twelve month period. "
    "4.2 Any increase is capped at four percent and requires ninety days' prior "
    "written notice to Client."
)


def test_offsets_resolve_back_to_the_source_text():
    for chunk in chunk_page(PAGE, max_tokens=40, overlap_tokens=8):
        assert PAGE[chunk.char_start : chunk.char_end].strip() == chunk.text


def test_chunks_are_ordered_and_cover_the_page():
    chunks = chunk_page(PAGE, max_tokens=40, overlap_tokens=8)
    assert len(chunks) > 1
    assert chunks[0].char_start == 0
    assert chunks == sorted(chunks, key=lambda c: c.char_start)
    assert chunks[-1].char_end <= len(PAGE)


def test_overlap_keeps_a_boundary_fact_retrievable():
    chunks = chunk_page(PAGE, max_tokens=40, overlap_tokens=16)
    joined = " ".join(chunk.text for chunk in chunks)
    assert "Net 45" in joined
    assert "ninety days" in joined


def test_section_breadcrumb_is_picked_up():
    chunks = chunk_page(PAGE, max_tokens=40, overlap_tokens=8)
    sections = {chunk.section for chunk in chunks if chunk.section}
    assert any("FEES" in section for section in sections)


def test_blank_page_yields_nothing():
    assert chunk_page("   \n\n  ") == []


def test_oversized_single_sentence_is_still_split():
    long_line = "x" * 5000
    chunks = chunk_page(long_line, max_tokens=50, overlap_tokens=10)
    assert len(chunks) > 1
    assert all(len(chunk.text) <= 50 * 4 + 1 for chunk in chunks)
