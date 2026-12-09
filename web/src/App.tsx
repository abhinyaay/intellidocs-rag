import { useCallback, useEffect, useRef, useState } from "react";
import { api, type AskResponse, type Citation, type DocumentOut, type Health } from "./api";
import { AnswerBody } from "./components/AnswerBody";
import { DocumentList } from "./components/DocumentList";
import { SourcePanel } from "./components/SourcePanel";

const SUGGESTIONS = [
  "What are the payment terms, and what happens if we pay late?",
  "How much notice do we need to give to terminate?",
  "Is the liability cap subject to any carve-outs?",
  "How many PTO days do employees get, and how much carries over?",
  "What does fault code E-204 mean and how do I fix it?",
  "What is the invoice total and when is it due?",
];

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [documents, setDocuments] = useState<DocumentOut[]>([]);
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<AskResponse | null>(null);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<Citation | null>(null);
  const [uploading, setUploading] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const refresh = useCallback(async () => {
    try {
      const [nextHealth, nextDocuments] = await Promise.all([api.health(), api.documents()]);
      setHealth(nextHealth);
      setDocuments(nextDocuments);
    } catch (exc) {
      setError(`API unreachable: ${(exc as Error).message}. Is the stack up?`);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function ask(text: string) {
    const trimmed = text.trim();
    if (trimmed.length < 3 || asking) return;
    setAsking(true);
    setError(null);
    setActive(null);
    try {
      const response = await api.ask(trimmed);
      setResult(response);
      setActive(response.citations[0] ?? null);
    } catch (exc) {
      setError((exc as Error).message);
      setResult(null);
    } finally {
      setAsking(false);
    }
  }

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    setError(null);
    for (const file of Array.from(files)) {
      setUploading(file.name);
      try {
        await api.upload(file);
      } catch (exc) {
        setError(`${file.name}: ${(exc as Error).message}`);
      }
    }
    setUploading(null);
    if (fileInput.current) fileInput.current.value = "";
    await refresh();
  }

  async function remove(id: string) {
    try {
      await api.remove(id);
      await refresh();
    } catch (exc) {
      setError((exc as Error).message);
    }
  }

  const abstained = result?.engine === "abstained";

  return (
    <div className="shell">
      <header className="top">
        <div className="brand">
          <span className="logo">ID</span>
          <div>
            <h1>IntelliDocs</h1>
            <p>Ask a folder of documents a question. Get the passage it came from.</p>
          </div>
        </div>
        {health && (
          <div className="status">
            <span className="badge">{health.documents} docs</span>
            <span className="badge">{health.chunks} chunks</span>
            <span className="badge badge-muted" title="Set ANTHROPIC_API_KEY for the Claude path">
              {health.answer_engine}
            </span>
            <span className="badge badge-muted">embeddings: {health.embeddings}</span>
          </div>
        )}
      </header>

      <main className={active ? "layout with-source" : "layout"}>
        <section className="column">
          <div
            className="dropzone"
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault();
              void upload(event.dataTransfer.files);
            }}
            onClick={() => fileInput.current?.click()}
          >
            <input
              ref={fileInput}
              type="file"
              multiple
              accept=".pdf,.txt,.md"
              hidden
              onChange={(event) => void upload(event.target.files)}
            />
            {uploading ? (
              <p>
                Indexing <strong>{uploading}</strong>… extracting, OCR-ing if needed, chunking,
                embedding.
              </p>
            ) : (
              <p>
                Drop PDFs here, or click to choose. Scanned pages are detected and read with
                OCR automatically.
              </p>
            )}
          </div>

          <form
            className="askbar"
            onSubmit={(event) => {
              event.preventDefault();
              void ask(question);
            }}
          >
            <input
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Ask in plain English — e.g. what are the payment terms?"
              aria-label="Your question"
            />
            <button type="submit" disabled={asking || question.trim().length < 3}>
              {asking ? "Searching…" : "Ask"}
            </button>
          </form>

          <div className="suggestions">
            {SUGGESTIONS.map((suggestion) => (
              <button
                key={suggestion}
                className="suggestion"
                onClick={() => {
                  setQuestion(suggestion);
                  void ask(suggestion);
                }}
              >
                {suggestion}
              </button>
            ))}
          </div>

          {error && <p className="error">{error}</p>}

          {result && (
            <article className={abstained ? "answer answer-abstained" : "answer"}>
              <div className="answer-head">
                <h2>{abstained ? "No grounded answer" : "Answer"}</h2>
                <div className="answer-meta">
                  <span className="badge badge-muted">{result.engine}</span>
                  <span className="badge badge-muted">{result.latency_ms} ms</span>
                  {/* Cosine similarity, not the fused rank score. The rank
                      score is ~1.0 for the top hit of every question ever
                      asked, so showing it as "top match 99%" put a
                      confidence next to an answer that had none. */}
                  <span className="badge badge-muted">
                    best passage {(result.top_similarity * 100).toFixed(0)}% similar
                  </span>
                </div>
              </div>

              <AnswerBody
                text={result.answer}
                citations={result.citations}
                onPick={setActive}
                activeId={active?.chunk_id ?? null}
              />

              {result.citations.length > 0 && (
                <div className="citations">
                  <h4>Sources</h4>
                  {result.citations.map((citation) => (
                    <button
                      key={citation.chunk_id}
                      className={
                        active?.chunk_id === citation.chunk_id
                          ? "citation citation-active"
                          : "citation"
                      }
                      onClick={() => setActive(citation)}
                    >
                      <span className="citation-marker">{citation.marker}</span>
                      <span className="citation-body">
                        <strong>{citation.document_title}</strong>
                        <span className="citation-sub">
                          page {citation.page}
                          {citation.section ? ` · ${citation.section}` : ""} ·{" "}
                          {citation.matched_by}
                        </span>
                      </span>
                      <span className="citation-score">
                        {(citation.similarity * 100).toFixed(0)}%
                      </span>
                    </button>
                  ))}
                </div>
              )}

              {abstained && (
                <p className="muted small">
                  {result.abstain_reason === "off_subject" ? (
                    <>
                      Passages cleared the similarity floor, but none of them
                      mention what you asked about, so the answer engine was
                      never called. A high similarity here means the retrieved
                      text is <em>shaped</em> like the question — not that it
                      answers it.
                    </>
                  ) : (
                    <>
                      Nothing in the index came close enough
                      (<code>MIN_SIMILARITY</code>), so the answer engine was
                      never called.
                    </>
                  )}{" "}
                  Abstaining beats inventing — the closest passages it did see
                  are listed below.
                </p>
              )}

              {result.considered.length > 0 && (
                <details className="considered">
                  <summary>
                    {result.considered.length} passage
                    {result.considered.length === 1 ? "" : "s"} retrieved but not cited
                  </summary>
                  {result.considered.map((citation) => (
                    <button
                      key={citation.chunk_id}
                      className="citation citation-dim"
                      onClick={() => setActive(citation)}
                    >
                      <span className="citation-body">
                        <strong>{citation.document_title}</strong>
                        <span className="citation-sub">
                          page {citation.page} · {citation.matched_by}
                        </span>
                      </span>
                      <span className="citation-score">
                        {(citation.similarity * 100).toFixed(0)}%
                      </span>
                    </button>
                  ))}
                </details>
              )}
            </article>
          )}

          <section className="panel">
            <h3>Indexed documents</h3>
            <DocumentList documents={documents} onDelete={(id) => void remove(id)} />
          </section>
        </section>

        {active && <SourcePanel citation={active} onClose={() => setActive(null)} />}
      </main>
    </div>
  );
}
