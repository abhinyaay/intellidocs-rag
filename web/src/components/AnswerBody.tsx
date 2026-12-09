import type { Citation } from "../api";

/**
 * Renders the answer text and turns every [n] marker into a clickable chip.
 * The chip is the whole point of the product: a claim you cannot trace is a
 * claim you cannot use.
 */
export function AnswerBody({
  text,
  citations,
  onPick,
  activeId,
}: {
  text: string;
  citations: Citation[];
  onPick: (citation: Citation) => void;
  activeId: string | null;
}) {
  const byMarker = new Map(citations.map((c) => [c.marker, c]));
  const parts = text.split(/(\[\d{1,2}\])/g);

  return (
    <p className="answer-text">
      {parts.map((part, index) => {
        const match = /^\[(\d{1,2})\]$/.exec(part);
        if (!match) return <span key={index}>{part}</span>;

        const citation = byMarker.get(Number(match[1]));
        if (!citation) return <span key={index}>{part}</span>;

        return (
          <button
            key={index}
            className={`chip${activeId === citation.chunk_id ? " chip-active" : ""}`}
            onClick={() => onPick(citation)}
            title={`${citation.document_title} — page ${citation.page}`}
          >
            {match[1]}
          </button>
        );
      })}
    </p>
  );
}
