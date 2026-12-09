from app.extract import extract_text_file, _normalise


def test_whitespace_is_collapsed_but_paragraphs_survive():
    cleaned = _normalise("Clause   one\n\n\n\nClause   two\n")
    assert cleaned == "Clause one\n\nClause two"


def test_text_file_is_paginated_so_citations_have_a_page():
    body = ("Paragraph about the notice period. " * 40 + "\n\n") * 8
    extraction = extract_text_file(body.encode())
    assert len(extraction.pages) > 1
    assert [page.number for page in extraction.pages] == list(
        range(1, len(extraction.pages) + 1)
    )
    assert extraction.mode == "text"


def test_empty_upload_still_produces_one_page():
    extraction = extract_text_file(b"")
    assert len(extraction.pages) == 1
    assert extraction.char_count == 0
