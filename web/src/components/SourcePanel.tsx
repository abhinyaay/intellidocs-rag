import { useEffect, useState } from "react";
import type { Citation } from "../api";

type PageChunk = {
  chunk_id: string;
  char_start: number;
  char_end: number;
  section: string | null;
  text: string;
};

const BASE =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ??
  "http://localhost:8000";

/**
 * Shows the cited passage inside the rest of its page, with the cited range
 * highlighted. Seeing the surrounding text is what lets someone judge whether
 * the answer took a clause out of context.
 */
export function SourcePanel({
  citation,
  onClose,
}: {
  citation: Citation;
  onClose: () => void;
}) {
  const [chunks, setChunks] = useState<PageChunk[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setChunks(null);
    setError(null);
    fetch(`${BASE}/documents/${citation.document_id}/page/${citation.page}`)
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json();
      })
      .then((body) => live && setChunks(body.chunks))
      .catch((exc) => live && setError(String(exc.message ?? exc)));
    return () => {
      live = false;
    };
  }, [citation.document_id, citation.page]);

  return (
    <aside className="source-panel">
      <header>
        <div>
          <span className="source-kicker">Source</span>
          <h3>{citation.document_title}</h3>
          <p className="source-meta">
            page {citation.page}
            {citation.section ? ` · ${citation.section}` : ""} ·{" "}
            <span className="mono">{citation.filename}</span>
          </p>
        </div>
        <button className="icon-button" onClick={onClose} aria-label="Close source panel">
          ✕
        </button>
      </header>

      <div className="source-badges">
        <span className="badge">match {(citation.score * 100).toFixed(0)}%</span>
        <span className="badge badge-muted">{citation.matched_by}</span>
        <span className="badge badge-muted">
          chars {citation.char_start}–{citation.char_end}
        </span>
      </div>

      <blockquote className="cited-quote">{citation.quote}</blockquote>

      <div className="source-context">
        <h4>In context on this page</h4>
        {error && <p className="error">Could not load the page: {error}</p>}
        {!chunks && !error && <p className="muted">Loading page…</p>}
        {chunks?.map((chunk) => (
          <p
            key={chunk.chunk_id}
            className={chunk.chunk_id === citation.chunk_id ? "context highlighted" : "context"}
          >
            {chunk.text}
          </p>
        ))}
      </div>
    </aside>
  );
}
