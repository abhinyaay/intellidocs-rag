"""The second gate: does the evidence actually mention what was asked?

A similarity floor alone cannot do this job, and the measurements say so
plainly. Against this corpus:

    answerable      0.610  0.643  0.665  0.710  0.711  0.760
    unanswerable    0.408  0.520  0.637  0.644

"What is our policy on office pets?" scores 0.644 — above the genuine
"What are the payment terms?" at 0.610. The populations overlap, so no
single threshold separates them, and picking one that excluded the pets
question would also throw away real answers.

The reason is not a bad embedder. "What is our policy on X" is shaped like
the handbook's policy language whatever X is, and a sentence embedding is
measuring exactly that shape. Topic proximity is not answerability.

So the first gate asks "is anything here close?" and this one asks "does
what we found contain the thing that was asked about?". A question's
distinctive words — crypto, pets, Kubernetes — have to appear in the
evidence we are about to quote. If they do not, the honest answer is that
the documents do not cover it, however familiar the prose looked.
"""
from __future__ import annotations

import re

#: Words that carry no subject matter. A question made only of these has
#: nothing for the gate to check, so the gate stands aside and lets the
#: similarity floor decide alone.
#:
#: Three groups, and the third is the interesting one:
#:
#:   * ordinary function words
#:   * question-form words — many, much, long, often
#:   * relational nouns — commitment, threshold, entitlement, period. These
#:     name the SHAPE of the answer wanted, a limit or a duration or an
#:     obligation, rather than its subject. Requiring a document to repeat
#:     them rejects good questions: the agreement states 99.5% monthly
#:     availability without ever using the word "commitment". The subject is
#:     the metric; the relational noun is just the asking.
#:
#: Nothing but stopwords belongs in this string. An earlier version carried
#: an explanatory comment inside it, and every word of the prose — including
#: the examples it was explaining — was split into the set.
STOPWORDS = frozenset("""
a an and any are as at be been before but by can could did do does doing for
from get give had has have how i if in into is it its may me must my need of
on or our out over owns say see shall should so some such than that the their
them then there these they this those to under up upon us want was we were
what when where which who whom why will with would you your
about after all also am because between during each more most no not now only
other same than too very
many much long often soon early every here
commitment commitments entitlement entitlements requirement requirements
obligation obligations threshold thresholds limit limits level levels
procedure procedures provision provisions period periods duration rate rates
amount amounts value values number numbers
company companies policy policies rule rules term terms condition conditions
document documents please tell explain describe summary detail details
""".split())

WORD = re.compile(r"[A-Za-z][A-Za-z0-9'-]*")

#: Below this many characters a word is too generic to anchor anything.
MIN_LEN = 4


def content_words(question: str) -> list[str]:
    """The words in a question that name its subject."""
    out = []
    for raw in WORD.findall(question.lower()):
        word = raw.strip("'-")
        if len(word) < MIN_LEN or word in STOPWORDS:
            continue
        if word not in out:
            out.append(word)
    return out


def _stem(word: str) -> str:
    """Enough stemming to match receipt/receipts and terminate/termination.

    Deliberately crude. A real stemmer would be better and would also be a
    dependency, a vocabulary and a language assumption; this is three
    suffixes and it is honest about being three suffixes.
    """
    # The y must be here. Without it "warranties" stemmed to "warrant" while
    # "warranty" stemmed to itself, so a question about the warranty period
    # failed to match a clause headed WARRANTIES — the stemmer disagreeing
    # with itself about a word pair it is specifically meant to join.
    # "ate" joins terminate/termination, which the ation rule alone split into
    # "terminate" and "termin".
    for suffix in ("ation", "ions", "ate", "ing", "ies", "ion", "es", "s", "y"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def mentioned(question: str, evidence: str) -> list[str]:
    """Which of the question's content words the evidence actually contains."""
    haystack = " ".join(_stem(w) for w in WORD.findall(evidence.lower()))
    found = []
    for word in content_words(question):
        if _stem(word) in haystack:
            found.append(word)
    return found


def required_matches(asked: int) -> int:
    """How many of a question's subject words a passage must contain.

    One is not enough, and the corpus showed why. "What is our policy on
    office pets?" matched "office" in a clause about a home office
    allowance; "How do I reset my Kubernetes cluster?" matched "reset" in a
    list of fault codes; "the penalty for late delivery of milestones"
    matched "late" on an invoice's late fee. In every case the word that
    matched was the common half of the subject and the word that named the
    subject — pets, Kubernetes, milestones — was absent from the corpus
    entirely.

    So: at least half the subject words, and never fewer than two once a
    question names more than one. A single-word subject still passes on
    that one word, because there is nothing else to ask for.
    """
    if asked <= 1:
        return 1
    return max(2, -(-asked // 2))  # ceil(asked / 2), floored at 2


def grounded(question: str, evidence: str) -> tuple[bool, list[str]]:
    """(is this passage on the asked subject, the words that say so)

    A question with no content words at all passes: there is nothing to
    check, and refusing it would be the gate inventing a reason.
    """
    asked = content_words(question)
    if not asked:
        return True, []
    hits = mentioned(question, evidence)
    return len(hits) >= required_matches(len(asked)), hits
