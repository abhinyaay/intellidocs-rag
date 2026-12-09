# IntelliDocs — document Q&A with citations you can check

Upload a folder of PDFs — contracts, manuals, handbooks, scanned invoices — and
ask questions in plain English. Every answer comes back with the **exact passage
it came from**: document, page, section, character range, and the surrounding
text so you can judge whether the clause was taken in context.

Scanned pages have no text layer, so they are detected and read with OCR before
indexing.

```
┌──────────────────────────────────────────────────────────────────────┐
│  Q: "How much notice do we need to give to terminate?"               │
├──────────────────────────────────────────────────────────────────────┤
│  Either party may terminate for convenience on thirty (30) days'     │
│  written notice [1]. A material breach can be terminated            │
│  immediately if it is not cured within fifteen (15) days [1].        │
│                                                                      │
│  SOURCES                                                             │
│  [1] Master Services Agreement · page 3 · 11. TERMINATION    91%    │
│      "11.1 Either party may terminate this Agreement for…"          │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Why this is not a wrapper around an LLM

Most "chat with your PDF" builds hand the model some text and hope the footnote
it writes is real. Three things here make the citation trustworthy:

**1. Citations come from the retriever, not the model.** Each chunk is stored
with the character range it occupies in its source page. A citation is a
pointer into that range, so the UI can re-read the original and highlight it.
Nothing is reconstructed from the model's output.

**2. The model's citation markers are validated.** If Claude writes `[7]` when
it was only given six passages, the marker is stripped and logged
(`app/llm.py::_validate_markers`). A footnote to a passage that was never
supplied is a fabrication, and it never reaches the UI.

**3. The system abstains, behind two gates.** For contract and compliance
work a confident wrong answer is worse than no answer, and one gate provably
does not get you there — see [Why abstention needs two gates](#why-abstention-needs-two-gates).
When it declines, the response says so and lists the closest passages it did
see, so you can judge for yourself.

---

## Run it

Needs Docker. No API keys, no accounts, no cloud services.

```bash
cp .env.example .env
make up          # build and start db + api + web
make seed        # generate and index the sample corpus
open http://localhost:5173
```

First boot downloads the embedding model (~130 MB) and caches it on a volume.
Watch it with `make logs`.

| | |
|---|---|
| UI | <http://localhost:5173> |
| API docs (OpenAPI) | <http://localhost:8000/docs> |
| Health / what's running | `make health` |

`make clean` removes the containers, the database and the model cache.

### Works with no API key

The default run costs nothing and needs no key. Embeddings are computed locally
on CPU via `fastembed` (ONNX). Answers are composed by an **extractive engine**
that assembles the answer out of the documents' own sentences — less fluent than
a model, completely faithful, and free.

Set `ANTHROPIC_API_KEY` in `.env` and restart to switch to Claude for the
writing step. Retrieval, citation resolution and the abstain rule are identical
either way; `/health` tells you which engine is live.

---

## The sample corpus

`make seed` generates four documents chosen to exercise different parts of the
pipeline:

| File | What it tests |
|---|---|
| `msa.pdf` | 3-page contract, numbered clauses — multi-hop questions, section breadcrumbs |
| `handbook.pdf` | policy document — the questions clients actually ask |
| `manual.pdf` | equipment manual with a fault-code table — exact-string retrieval (`E-204`) |
| `invoice-scanned.pdf` | **image only, no text layer** — unsearchable until OCR runs |

That last one is the interesting one. Before OCR, `pypdf` extracts zero
characters from it. After OCR, "what is the invoice total and when is it due?"
answers correctly, and the document list shows an `OCR p1` flag.

Questions worth trying:

- *What are the payment terms, and what happens if we pay late?* — one answer, two clauses
- *Is the liability cap subject to any carve-outs?* — the carve-out is in a different sub-clause from the cap
- *What does fault code E-204 mean and how do I fix it?* — the fix lives in a different section; keyword retrieval finds the code, semantic retrieval finds the remedy
- *What is our parental leave policy?* — **not in the corpus.** The system abstains instead of improvising.

---

## Architecture

```
            upload (PDF / TXT / MD)
                     │
         ┌───────────▼────────────┐
         │  extract.py            │   pypdf per page
         │                        │   page text < OCR_MIN_CHARS?
         │                        │     → rasterise (poppler)
         │                        │     → Tesseract
         └───────────┬────────────┘   mode: text | ocr | mixed
                     │
         ┌───────────▼────────────┐
         │  chunking.py           │   sentence-aware, ~320 tokens,
         │                        │   60-token overlap,
         │                        │   KEEPS (char_start, char_end)
         │                        │   + nearest heading
         └───────────┬────────────┘
                     │
         ┌───────────▼────────────┐
         │  embeddings.py         │   fastembed / bge-small-en-v1.5
         │                        │   local CPU, 384-dim
         └───────────┬────────────┘
                     │
         ┌───────────▼────────────┐
         │  Postgres 16 + pgvector│   documents, chunks, query_log
         │                        │   HNSW index, cosine
         └───────────┬────────────┘
                     │
   question ─────────┤
                     │
         ┌───────────▼────────────┐
         │  retrieve.py           │   pgvector ANN  ┐
         │                        │   full-text     ┤ reciprocal rank fusion
         │                        │   one hit/page  ┘
         └───────────┬────────────┘
                     │
         ┌───────────▼────────────┐
         │  answer.py             │   below MIN_SIMILARITY → abstain
         │                        │   off-subject         → abstain
         │  llm.py                │   Claude (validated markers)
         │                        │   or extractive (quotes only)
         └───────────┬────────────┘
                     │
                  answer + resolvable citations
```

### Hybrid retrieval, and why

Pure vector search is good at *meaning* and bad at *strings*. "What is the
notice period?" is semantic. "Clause 11.4", "Net 45" and "E-204" are lexical —
embeddings blur them into neighbours. So both run, and the two ranked lists are
merged with reciprocal rank fusion (`retrieve.py`). Each hit records whether it
was found semantically, lexically or both; the UI shows which, because it is
genuinely useful when tuning a corpus.

One passage per page is kept. Without that, three overlapping chunks from the
same page crowd out the second document that held the other half of the answer.

### Why abstention needs two gates

The fused rank score is good for **ordering** and useless as a **confidence**.
Reciprocal rank fusion is a function of rank alone, so the best of a bad set
scores exactly as high as the best of a good one — the top hit normalises to
~1.0 for every question ever asked, including questions about nothing. An
earlier version thresholded on it, and the gate could not fire.

So gate 1 reads raw cosine similarity instead. That is a real measurement, and
it is still not enough. Against this corpus:

| | similarities |
|---|---|
| answerable | 0.609 0.610 0.643 0.648 0.653 0.665 0.675 0.710 0.711 0.760 |
| unanswerable | 0.408 0.520 0.597 0.620 0.632 0.637 0.643 **0.644** |

*What is our policy on office pets?* scores **0.644** — above the genuine
*What are the payment terms?* at 0.610. The populations overlap, so no
threshold separates them, and one strict enough to reject the pets question
would throw away real answers.

This is not a weak embedder. *"What is our policy on X"* is shaped like the
handbook's policy language whatever X is, and a sentence embedding measures
exactly that shape. **Topic proximity is not answerability.**

Gate 2 therefore asks a different question: does the passage we are about to
quote actually mention what was asked about? A question's subject words have
to appear in it — at least half of them, and never fewer than two once a
question names more than one. One is too few, and the corpus proved it: *office
pets* matched **office** in a clause about a home office allowance, *reset my
Kubernetes cluster* matched **reset** in a list of fault codes, *penalty for
late delivery* matched **late** on an invoice's late fee. Each time the word
that matched was the common half of the subject and the word that named it was
absent entirely.

Checked per passage, too. Concatenating the whole retrieved set and searching
that was the obvious implementation and far too permissive: across a dozen
chunks some stray word matches almost anything. Evidence for a claim is one
passage that supports it, not a bag of words assembled from four documents.

```bash
make probe        # 17 cases, both directions
```

**What it costs.** The gate is lexical, so it cannot see through synonyms.
*"What interest is charged on overdue amounts?"* is answered by clause 3.4 —
which says *accrue* and *past due* — and gets an abstention. `make probe`
reports that case rather than hiding it, because the same strictness is what
rejects the four questions above that outscore real ones. Scoring the question
against individual sentences with the embedder, rather than against whole
chunks lexically, is the fix and is a larger change than this gate.

### Chunking

Sentence-aware with overlap, and — the part that matters — every chunk keeps
the character range it came from. `test_chunking.py` asserts that
`page_text[chunk.char_start:chunk.char_end] == chunk.text` for every chunk. If
that invariant breaks, citations start pointing at the wrong text, which is the
only truly unacceptable failure in a product like this.

Each chunk is also prefixed with its breadcrumb (`title | page 3 | 11.
TERMINATION`) before embedding. "30 days' written notice" is ambiguous on its
own and unambiguous under its heading.

---

## API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/documents` | Upload and index a file (multipart). 409 on duplicate content |
| `GET` | `/documents` | List indexed documents with page/chunk counts and OCR flags |
| `GET` | `/documents/{id}/page/{n}` | Read a page as chunks, for highlighting in context |
| `DELETE` | `/documents/{id}` | Remove a document and its chunks |
| `POST` | `/ask` | Question in, answer + citations out |
| `GET` | `/history` | Recent questions, engine used, abstention rate |
| `GET` | `/health` | Counts, live answer engine, embedding backend |

```bash
make ask Q="is the liability cap subject to any carve-outs?"
```

Duplicate uploads are rejected by SHA-256 of the content, not by filename —
`contract.pdf` and `contract (1).pdf` are the same document.

---

## Tests

```bash
make test        # in the container
cd api && python -m pytest -q
```

18 tests covering the parts where a silent bug would be invisible in a demo but
ruinous in production:

- chunk offsets resolve back to the exact source text
- overlap keeps a fact that straddles a chunk boundary retrievable
- oversized single "sentences" (tables, address blocks) still get split
- hallucinated citation markers are stripped
- the extractive engine only ever quotes, and declines when it has nothing
- the hashed embedding fallback is unit-length and deterministic

---

## Configuration

Everything is in `.env` (see `.env.example`). The ones worth touching:

| Variable | Default | Effect |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(empty)* | Empty = free extractive engine. Set = Claude writes the answer |
| `MIN_SIMILARITY` | `0.42` | Gate 1: raw cosine floor. Never the fused rank score — that is ~1.0 for the top hit of every question |
| `TOP_K` | `6` | Passages passed to the answer engine |
| `CHUNK_TOKENS` / `CHUNK_OVERLAP` | `320` / `60` | Chunk size. Smaller = sharper citations, more of them |
| `OCR_MIN_CHARS` | `120` | A page with less extracted text than this is re-read with OCR |

---

## Stack

Python 3.12 · FastAPI · SQLAlchemy 2 · Postgres 16 + pgvector (HNSW) ·
fastembed / bge-small-en-v1.5 · Tesseract + poppler · Anthropic SDK (optional) ·
React 18 + TypeScript + Vite · Docker Compose

## Recording the demo

`DEMO.md` has the walkthrough: what to click, in what order, what to say, and
the two moments that land best on camera (the OCR'd invoice, and the system
refusing to answer a question the documents do not cover).

## Licence

MIT — see `LICENSE`.
