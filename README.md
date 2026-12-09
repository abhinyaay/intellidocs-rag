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

**3. The system abstains.** If nothing clears the confidence floor
(`MIN_SCORE`), the answer engine is never called at all. The response says it
could not find the answer and lists the closest passages it did see. For
contract and compliance work, a confident wrong answer is worse than no answer.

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
         │  answer.py             │   below MIN_SCORE → abstain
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
| `MIN_SCORE` | `0.25` | Confidence floor. Raise it to abstain more readily |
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
