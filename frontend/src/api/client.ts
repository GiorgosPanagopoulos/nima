import type {
  Answer, Briefing, BriefingSummary, GenerateResult, IngestResult, SearchHit, SharePack, Source, Topic,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE ?? "").replace(/\/$/, "") + "/api/v1";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = await res.json();
      msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch { /* non-JSON error */ }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  topics: () => req<Topic[]>("/topics"),
  sources: () => req<Source[]>("/sources"),
  ingest: () => req<IngestResult>("/ingest", { method: "POST" }),
  briefings: (limit = 50) => req<BriefingSummary[]>(`/briefings?limit=${limit}`),
  briefing: (id: string) => req<Briefing>(`/briefings/${encodeURIComponent(id)}`),
  generate: (hours: number, topic_ids: string[] | null) =>
    req<GenerateResult>("/briefings/generate", { method: "POST", body: JSON.stringify({ hours, topic_ids }) }),
  regenerateShare: (id: string, s: number, e: number) =>
    req<SharePack>(`/briefings/${encodeURIComponent(id)}/sections/${s}/events/${e}/share`, { method: "POST" }),
  search: (q: string, hours: number, signal?: AbortSignal) =>
    req<SearchHit[]>(`/search?${new URLSearchParams({ q, hours: String(hours) })}`, { signal }),
  ask: (question: string, hours: number, signal?: AbortSignal) =>
    req<Answer>("/ask", { method: "POST", body: JSON.stringify({ question, hours }), signal }),
  htmlUrl: (id: string) => `${BASE}/briefings/${encodeURIComponent(id)}/html`,
};
