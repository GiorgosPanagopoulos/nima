import type {
  Answer, AppConfig, AuthMe, Briefing, BriefingJob, BriefingSummary, DigestResult, FollowedStory, IngestReport, Preferences, SearchHit, SharePack, Source, Topic, TotpSetup,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE ?? "").replace(/\/$/, "") + "/api/v1";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

/** Fired when a request needs a session (accounts on, signed out or expired). */
export const UNAUTHORIZED = "nima:unauthorized";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    ...init,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (res.status === 401 && !path.startsWith("/auth/")) window.dispatchEvent(new Event(UNAUTHORIZED));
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
  me: () => req<AuthMe>("/auth/me"),
  login: (email: string) => req<{ sent: boolean }>("/auth/login", { method: "POST", body: JSON.stringify({ email }) }),
  verify: (token: string) => req<{ mfa_required: boolean }>("/auth/verify", { method: "POST", body: JSON.stringify({ token }) }),
  mfa: (code: string) => req<{ ok: boolean }>("/auth/mfa", { method: "POST", body: JSON.stringify({ code }) }),
  logout: () => req<{ ok: boolean }>("/auth/logout", { method: "POST" }),
  totpSetup: () => req<TotpSetup>("/auth/totp/setup", { method: "POST" }),
  totpEnable: (code: string) => req<{ recovery_codes: string[] }>("/auth/totp/enable", { method: "POST", body: JSON.stringify({ code }) }),
  totpDisable: (code: string) => req<{ ok: boolean }>("/auth/totp/disable", { method: "POST", body: JSON.stringify({ code }) }),
  recoveryCodes: (code: string) => req<{ recovery_codes: string[] }>("/auth/recovery-codes", { method: "POST", body: JSON.stringify({ code }) }),
  exportData: () => req<unknown>("/auth/export"),
  deleteAccount: (confirm_email: string, code: string) =>
    req<{ deleted: boolean }>("/auth/delete", { method: "POST", body: JSON.stringify({ confirm_email, code }) }),
  htmlUrl: (id: string) => `${BASE}/briefings/${encodeURIComponent(id)}/html`,
  printUrl: (id: string) => `${BASE}/briefings/${encodeURIComponent(id)}/html?print=1`,
  exportUrl: (id: string, format: "md" | "json") => `${BASE}/briefings/${encodeURIComponent(id)}/export?format=${format}`,
  deleteBriefing: (id: string) => req<null>(`/briefings/${encodeURIComponent(id)}`, { method: "DELETE" }),
  deleteBriefings: (ids: string[]) => req<{ deleted: number }>("/briefings/delete", { method: "POST", body: JSON.stringify({ ids }) }),
};
