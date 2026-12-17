// Mirrors app/models.py
export type Kind = "fact" | "estimate" | "commentary";
export type Importance = "low" | "medium" | "high";

export interface Source { id: string; name: string; url: string; feed_url: string; enabled: boolean; lang?: string }
export interface Topic { id: string; name: string; description: string; keywords: string[]; match_all?: boolean }

export interface Development { text: string; kind: Kind; article_ids: string[] }

export interface EventSynthesis {
  title: string;
  summary: string;
  key_developments: Development[];
  common_points: string[];
  differences_between_sources: string[];
  analysis: string;
  assessment: string;
  importance: Importance;
  source_article_ids: string[];
}

export interface SourceRef {
  article_id: string;
  source_name: string;
  title: string;
  url: string;
  published_at: string;
  image_url: string | null;
}

export interface SocialPosts { linkedin: string; facebook: string; x: string }
export type Platform = keyof SocialPosts;
export interface SharePack { url: string; posts: SocialPosts; intents: Record<Platform, string> }

export interface BriefingEvent {
  synthesis: EventSynthesis;
  sources: SourceRef[];
  independent_sources: number;
  image: SourceRef | null;
  share: SharePack | null;
}

export interface BriefingSection { topic_id: string; topic_name: string; events: BriefingEvent[] }
export interface BriefingStats { articles_count: number; events_count: number; sources_count: number }

export interface Briefing {
  id: string;
  title: string;
  type: "manual" | "scheduled";
  period_from: string;
  period_to: string;
  created_at: string;
  llm_model: string;
  embedding_model: string;
  sections: BriefingSection[];
  stats: BriefingStats;
  errors: string[];
}

export interface BriefingCover { title: string; topic_name: string; importance: Importance; image_url: string | null }
export type BriefingSummary = Pick<Briefing, "id" | "title" | "created_at" | "stats" | "type"> & { cover?: BriefingCover | null };

export type JobStage = "queued" | "collect" | "embed" | "group" | "write" | "save" | "done";
export interface BriefingJob {
  id: string;
  status: "queued" | "running" | "done" | "error";
  stage: JobStage;
  percent: number;
  articles: number;
  events_done: number;
  events_total: number;
  briefing_id: string | null;
  error: string | null;
  created_at: number; // epoch seconds
  started_at: number | null;
  finished_at: number | null;
}


export interface EmailPrefs {
  enabled: boolean;
  recipients: string[];
  topic_ids: string[] | null; // null: same as followed topics
  times: string[]; // "HH:MM", local time
  hours: number;
  only_if_high: boolean;
  follow_alerts: boolean;
}
export interface PushPrefs { follow_alerts: boolean; briefings: boolean }
export interface Preferences { topic_ids: string[]; email: EmailPrefs; push: PushPrefs }

export interface AppConfig {
  auth_enabled: boolean;
  llm_model: string;
  social_sharing_enabled: boolean;
  email_configured: boolean;
  scheduler_enabled: boolean;
  push_configured: boolean;
  timezone: string;
}

export interface DigestResult { sent: boolean; reason?: string; briefing_id?: string; recipients?: number; push?: { sent: number; removed: number } }

export interface StoryUpdate {
  article_id: string;
  source_name: string;
  title: string;
  url: string;
  published_at: string;
  image_url: string | null;
  similarity: number;
  found_at: string;
  seen: boolean;
  notified: boolean;
}

// Mirrors app/ask.py
export interface SearchHit {
  article_id: string;
  source_name: string;
  title: string;
  url: string;
  published_at: string;
  snippet: string;
  score: number;
  rerank_score: number | null;
  origin_group: number;
}

export interface Citation { n: number; article_id: string; source_name: string; title: string; url: string; published_at: string }
export interface AnswerClaim { text: string; kind: Kind; citations: number[] }

export interface Answer {
  question: string;
  answerable: boolean;
  claims: AnswerClaim[];
  gaps: string;
  citations: Citation[];
  independent_sources: number;
  retrieved: number;
  period_hours: number;
  llm_model: string;
  rerank_model: string | null;
}

export interface FollowedStory {
  id: string;
  event_key: string;
  title: string;
  summary: string;
  topic_id: string | null;
  briefing_id: string;
  image_url: string | null;
  created_at: string;
  last_checked_at: string;
  updates: StoryUpdate[];
  unseen: number;
}

export interface IngestReport {
  sources: Record<string, { fetched: number; new: number; error: string | null }>;
  follows: { stories_updated: number; new_articles: number; emailed: boolean };
}

export const eventKey = (ids: string[]) => [...ids].sort().join(",");

export interface AuthUser { id: string; email: string; created_at: string; totp_enabled: boolean; recovery_codes_left: number }
export interface AuthMe { auth_enabled: boolean; user: AuthUser | null }
export interface TotpSetup { secret: string; otpauth_uri: string; qr_data_uri: string }
