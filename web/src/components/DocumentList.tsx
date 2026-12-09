import type { DocumentOut } from "../api";

export function DocumentList({
  documents,
  onDelete,
}: {
  documents: DocumentOut[];
  onDelete: (id: string) => void;
}) {
  if (documents.length === 0) {
    return (
      <p className="muted small">
        No documents indexed yet. Drop a PDF above, or run <code>make seed</code> to load the
        sample contract, handbook, manual and scanned invoice.
      </p>
    );
  }

  return (
    <ul className="doc-list">
      {documents.map((doc) => {
        const ocrPages = (doc.meta?.ocr_pages as number[] | undefined) ?? [];
        return (
          <li key={doc.id}>
            <div className="doc-main">
              <span className="doc-title">{doc.title}</span>
              <span className="doc-sub">
                {doc.page_count} {doc.page_count === 1 ? "page" : "pages"} ·{" "}
                {doc.chunk_count} chunks
                {doc.extraction !== "text" && (
                  <>
                    {" · "}
                    <span className="ocr-flag">
                      OCR{ocrPages.length ? ` p${ocrPages.join(", p")}` : ""}
                    </span>
                  </>
                )}
              </span>
              {doc.status !== "ready" && (
                <span className="doc-status">
                  {doc.status}
                  {doc.error ? `: ${doc.error}` : ""}
                </span>
              )}
            </div>
            <button
              className="icon-button"
              onClick={() => onDelete(doc.id)}
              aria-label={`Remove ${doc.title}`}
              title="Remove from the index"
            >
              ✕
            </button>
          </li>
        );
      })}
    </ul>
  );
}
