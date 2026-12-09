# Demo script — IntelliDocs

**Target length: 2:30.** Nobody on Upwork watches past three minutes.

Record at 1440×900 or 1920×1080, browser zoom 110%, no bookmarks bar, no
notifications. QuickTime (⌘⇧5) or Loom both work. Talk over it — a silent
screen recording reads as a student project.

---

## Before you hit record

```bash
cd 01-intellidocs-rag
cp .env.example .env
make up                 # wait for the model download to finish
make seed               # indexes all four sample documents
make health             # confirm: 4 documents, ~90 chunks
```

Then **delete the scanned invoice from the UI** (the ✕ next to it). You are
going to re-upload it on camera — that is the best twelve seconds of the video.

Have these two tabs open:
1. <http://localhost:5173> — the UI
2. <http://localhost:8000/docs> — OpenAPI, for the last beat

Keep `make logs` running in a terminal you can cut to.

---

## Shot list

### 0:00–0:12 — the problem, in one sentence
Open on the UI with three documents already indexed.

> "A client sends you a folder of contracts and manuals and wants answers out
> of it. The hard part isn't the answer — it's proving where the answer came
> from. This does that."

### 0:12–0:40 — a real question
Click the suggestion **"What are the payment terms, and what happens if we pay
late?"**

Let the answer render. Then point at the citation chips.

> "Net 45, and 1% a month interest after fifteen days. Two different clauses,
> one answer — and every claim has a numbered marker."

Click chip **[1]**. The source panel opens on the right.

> "That's the actual clause from the actual page. Page 2, section 3, Fees and
> Payment. The highlighted block is the exact character range the answer used —
> and you can see the text around it, so you can tell it wasn't quoted out of
> context."

### 0:40–1:05 — the OCR moment
Drag `samples/invoice-scanned.pdf` onto the dropzone.

> "This one's a scan. No text layer at all — a normal PDF reader finds zero
> characters in it."

While it indexes (8–15 seconds), cut to the terminal running `make logs` so the
extraction lines scroll past. Back to the UI: the document list now shows
**`OCR p1`** in gold.

Ask: **"What is the invoice total and when is it due?"**

> "41,150 dollars, due 21 March, Net 45. That came out of a photograph of a
> page — Tesseract read it, then it got chunked and embedded like everything
> else."

Click the citation so the OCR'd text shows in the source panel.

### 1:05–1:35 — multi-document, exact-string retrieval
Ask: **"What does fault code E-204 mean and how do I fix it?"**

> "This is the question that breaks pure vector search. 'E-204' is a string —
> embeddings turn it into something that looks a lot like E-205 and E-250. So
> keyword search runs alongside the vector search and the two rankings get
> fused."

Point at the `semantic + keyword` label on the citation.

> "That tag tells you how each passage was found. The code came from keyword
> matching, the fix came from a different section by meaning."

### 1:35–2:00 — the part that sells it
Ask: **"What is our parental leave policy?"**

Let the red "No grounded answer" panel render.

> "That's not in any of these documents. It doesn't guess. It tells you nothing
> matched, and it shows you the closest passages it did see, so you know
> whether to upload another document or rephrase.
>
> For contract review, a confident wrong answer is worse than no answer. Most
> demos skip this. It's the first thing I'd want to see."

Expand **"passages retrieved but not cited"** briefly.

### 2:00–2:20 — it's a real service, not a notebook
Switch to <http://localhost:8000/docs>.

> "Everything's behind a documented API — upload, ask, history, health. The
> front end is just one client. Drops into an existing app or a Slack bot
> without touching the pipeline."

Expand `POST /ask` and show the response schema (`citations` with
`char_start` / `char_end`).

### 2:20–2:30 — close
> "Postgres with pgvector, FastAPI, React. Runs on one machine with Docker
> Compose, no API keys needed — embeddings are local and the answer engine
> falls back to extractive quoting when there's no key. Add a Claude key and
> the writing gets better; the citations are identical either way.
>
> Repo's linked below."

---

## Lines worth having ready

**"Does it hallucinate?"**
> Markers that point at a passage the model wasn't given are stripped before
> the answer renders — there's a test for it. And below the confidence floor it
> abstains instead of answering.

**"How big a corpus?"**
> HNSW on pgvector handles a few hundred thousand chunks on one Postgres box
> comfortably. Past that you shard by tenant or move the index out. The
> interesting limit is usually OCR throughput, not search.

**"What would you change for production?"**
> Background ingestion with a queue instead of indexing inside the upload
> request, per-tenant isolation, a reranker on the fused top-20, and evaluation
> on a labelled question set so retrieval changes can be measured instead of
> argued about.

---

## Thumbnail

Screenshot the answer panel with the source panel open and a citation
highlighted. That one frame says "cited answers" without a word of text.
