const BASE =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ??
  "http://localhost:8000";

export type Citation = {
  marker: number | null;
  chunk_id: string;
  document_id: string;
  document_title: string;
  filename: string;
  page: number;
  section: string | null;
  quote: string;
  char_start: number;
  char_end: number;
  score: number;
  similarity: number;
  matched_by: string;
};

export type AskResponse = {
  question: string;
  answer: string;
  engine: string;
  abstain_reason: string | null;
  citations: Citation[];
  considered: Citation[];
  top_score: number;
  top_similarity: number;
  latency_ms: number;
};

export type DocumentOut = {
  id: string;
  filename: string;
  title: string;
  page_count: number;
  chunk_count: number;
  extraction: string;
  status: string;
  error: string | null;
  meta: Record<string, unknown>;
  created_at: string;
};

export type Health = {
  status: string;
  documents: number;
  chunks: number;
  answer_engine: string;
  embeddings: string;
  model: string | null;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, init);
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      /* keep the status line */
    }
    throw new Error(detail);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  health: () => request<Health>("/health"),
  documents: () => request<DocumentOut[]>("/documents"),
  ask: (question: string) =>
    request<AskResponse>("/ask", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question }),
    }),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DocumentOut>("/documents", { method: "POST", body: form });
  },
  remove: (id: string) => request<void>(`/documents/${id}`, { method: "DELETE" }),
};
