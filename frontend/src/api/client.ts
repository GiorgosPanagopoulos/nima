import type {
  Answer, AppConfig, Briefing, BriefingJob, BriefingSummary, DigestResult, FollowedStory, IngestReport, Preferences, SearchHit, SharePack, Source, Topic,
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
      const d = body.detail;
      msg = typeof d === "string" ? d
        : Array.isArray(d) ? d.map((e: { msg?: string }) => e.msg ?? JSON.stringify(e)).join("; ")
        : JSON.stringify(d ?? body);
    } catch { /* non-JSON error */ }
    throw new ApiError(res.status, msg);
  }
  return (res.status === 204 ? null : res.json()) as Promise<T>;
}

export const api = {
  topics: () => req<Topic[]>("/topics"),
  sources: () => req<Source[]>("/sources"),
  ingest: () => req<IngestReport>("/ingest", { method: "POST" }),
  briefings: (limit = 50) => req<BriefingSummary[]>(`/briefings?limit=${limit}`),
  briefing: (id: string) => req<Briefing>(`/briefings/${encodeURIComponent(id)}`),
  generate: (hours: number, topic_ids: string[] | null) =>
    req<BriefingJob>("/briefings/generate", { method: "POST", body: JSON.stringify({ hours, topic_ids }) }),
  job: (id: string) => req<BriefingJob>(`/jobs/${encodeURIComponent(id)}`),
  regenerateShare: (id: string, s: number, e: number) =>
    req<SharePack>(`/briefings/${encodeURIComponent(id)}/sections/${s}/events/${e}/share`, { method: "POST" }),
  config: () => req<AppConfig>("/config"),
  preferences: () => req<Preferences>("/preferences"),
  savePreferences: (p: Preferences) => req<Preferences>("/preferences", { method: "PUT", body: JSON.stringify(p) }),
  emailBriefing: (id: string, to: string[] | null) =>
    req<{ sent: boolean; recipients: number }>(`/briefings/${encodeURIComponent(id)}/email`, {
      method: "POST",
      body: JSON.stringify({ to }),
    }),
  follows: () => req<FollowedStory[]>("/follows"),
  follow: (briefing_id: string, section: number, event: number) =>
    req<FollowedStory>("/follows", { method: "POST", body: JSON.stringify({ briefing_id, section, event }) }),
  unfollow: (id: string) => req<null>(`/follows/${encodeURIComponent(id)}`, { method: "DELETE" }),
  markSeen: (id: string) => req<FollowedStory>(`/follows/${encodeURIComponent(id)}/seen`, { method: "POST" }),
  checkFollows: () => req<IngestReport["follows"]>("/follows/check", { method: "POST" }),
  pushKey: () => req<{ public_key: string }>("/push/key"),
  pushSubscribe: (sub: PushSubscriptionJSON) => req<{ id: string }>("/push/subscribe", { method: "POST", body: JSON.stringify(sub) }),
  pushUnsubscribe: (endpoint: string) => req<{ removed: boolean }>("/push/unsubscribe", { method: "POST", body: JSON.stringify({ endpoint }) }),
  pushTest: () => req<{ sent: number; removed: number }>("/push/test", { method: "POST" }),
  runDigest: () => req<DigestResult>("/digest/run", { method: "POST" }),
  search: (q: string, hours: number, signal?: AbortSignal) =>
    req<SearchHit[]>(`/search?${new URLSearchParams({ q, hours: String(hours) })}`, { signal }),
  ask: (question: string, hours: number, signal?: AbortSignal) =>
    req<Answer>("/ask", { method: "POST", body: JSON.stringify({ question, hours }), signal }),
  htmlUrl: (id: string) => `${BASE}/briefings/${encodeURIComponent(id)}/html`,
};
