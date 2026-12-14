// Mirrors app/models.py
export type Kind = "fact" | "estimate" | "commentary";
export type Importance = "low" | "medium" | "high";

export interface Source { id: string; name: string; url: string; feed_url: string; enabled: boolean }
export interface Topic { id: string; name: string; description: string; keywords: string[] }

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

export type BriefingSummary = Pick<Briefing, "id" | "title" | "created_at" | "stats" | "type">;

export interface GenerateResult { id: string; stats: BriefingStats; errors: string[] }
export interface IngestResult { [k: string]: unknown }

// Mirrors app/ask.py
export interface SearchHit {
  article_id: string;
  source_name: string;
  title: string;
  url: string;
  published_at: string;
  snippet: string;
  score: number;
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
}
