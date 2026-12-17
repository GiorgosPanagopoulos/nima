import type { Briefing, BriefingEvent, BriefingSection } from "../api/types";

export interface RankedEvent { e: BriefingEvent; s: BriefingSection; si: number; ei: number }

const RANK = { high: 2, medium: 1, low: 0 } as const;

export const eventAnchor = (si: number, ei: number) => `ev-${si}-${ei}`;

/** All events, most important first; ties go to the event with more independent sources. Same title once. */
export function rankedEvents(b: Briefing): RankedEvent[] {
  const seen = new Set<string>();
  return b.sections
    .flatMap((s, si) => s.events.map((e, ei) => ({ e, s, si, ei })))
    .sort((x, y) => RANK[y.e.synthesis.importance] - RANK[x.e.synthesis.importance] || y.e.independent_sources - x.e.independent_sources)
    .filter(({ e }) => !seen.has(e.synthesis.title) && !!seen.add(e.synthesis.title));
}
