"""The second gate, which decides whether evidence is on the asked subject.

Each test here is a case the system got wrong at some point.
"""
from __future__ import annotations

import pytest

from app.grounding import STOPWORDS, content_words, grounded, mentioned, required_matches

HANDBOOK_PTO = (
    "SECTION 3 — PAID TIME OFF 3.1 Full-time employees accrue 18 days of paid "
    "time off per year, accruing at 1.5 days per completed month of service."
)
HANDBOOK_KIT = (
    "SECTION 6 — EQUIPMENT 6.1 Each employee is issued a laptop on a 36-month "
    "refresh cycle. 6.2 A home office allowance of USD 500 is available once "
    "every two years, claimed through the expenses system."
)
MSA_WARRANTY = (
    "9. WARRANTIES 9.1 Supplier warrants that the Services will be performed "
    "in a professional and workmanlike manner by suitably qualified personnel."
)
MANUAL_FAULTS = (
    "4. FAULT CODES E-101 — Mains undervoltage. Supply dropped below 198 VAC. "
    "Check for a jammed belt or a seized idler bearing before resetting."
)


def test_one_matched_word_is_not_enough_for_a_two_word_subject():
    """The case that justifies the whole rule.

    "office pets" matched "office" in a clause about a home office
    allowance, and the system answered a question about pets with the
    equipment policy. The word that matched was the common half of the
    subject; the word that named it was absent from the corpus entirely.
    """
    on_subject, hits = grounded("What is our policy on office pets?", HANDBOOK_KIT)
    assert hits == ["office"]
    assert on_subject is False


def test_a_single_word_subject_passes_on_that_one_word():
    """There is nothing else to ask for."""
    assert content_words("What are the payment terms?") == ["payment"]
    assert grounded("What are the payment terms?", "3.3 Invoices are payable Net 45 days")[0] is False
    assert grounded("What are the payment terms?", "FEES AND PAYMENT 3.1 Client shall pay")[0] is True


def test_half_the_subject_words_is_the_bar():
    assert required_matches(1) == 1
    assert required_matches(2) == 2
    assert required_matches(3) == 2
    assert required_matches(4) == 2
    assert required_matches(5) == 3
    assert required_matches(6) == 3


def test_a_question_the_corpus_answers_in_different_words_still_matches():
    question = "How many days of annual leave do employees get?"
    assert "many" in STOPWORDS, "question-form words inflate the required count"
    assert content_words(question) == ["days", "annual", "leave", "employees"]
    assert grounded(question, HANDBOOK_PTO)[0] is True


def test_the_stemmer_agrees_with_itself_about_warranty():
    """It did not. "warranties" stemmed to "warrant" and "warranty" stemmed
    to itself, so a question about the warranty failed to match a clause
    headed WARRANTIES."""
    assert mentioned("What does the warranty say?", MSA_WARRANTY) == ["warranty"]


def test_relational_nouns_do_not_count_as_subject():
    """The agreement states 99.5% uptime and never says "commitment". The
    subject is the metric; the relational noun is the asking."""
    assert content_words("What is the uptime commitment?") == ["uptime"]
    assert content_words("What is the expense receipt threshold?") == ["expense", "receipt"]


def test_the_stopword_list_contains_only_stopwords():
    """An explanatory comment once lived inside the string that builds this
    set, so every word of the prose became a stopword — including "uptime",
    the example it was explaining, which silently emptied that question of
    all subject words."""
    for word in ("uptime", "pets", "warranty", "kubernetes", "invoice", "payment", "leave"):
        assert word not in STOPWORDS


@pytest.mark.parametrize(
    "question",
    [
        "How do I reset my Kubernetes cluster?",
        "What is our policy on office pets?",
    ],
)
def test_questions_the_corpus_cannot_answer_are_rejected(question):
    for passage in (HANDBOOK_PTO, HANDBOOK_KIT, MSA_WARRANTY, MANUAL_FAULTS):
        assert grounded(question, passage)[0] is False, passage[:40]


def test_a_question_with_no_subject_words_is_let_through():
    """Nothing to check. Refusing would be the gate inventing a reason."""
    assert grounded("What is it?", HANDBOOK_PTO) == (True, [])
