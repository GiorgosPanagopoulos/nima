import { Link } from "react-router";
import { api } from "../api/client";
import type { BriefingSummary } from "../api/types";
import FeaturedBriefing from "../components/FeaturedBriefing";
import { ErrorBox, Loading } from "../components/Status";
import Thumb from "../components/Thumb";
import Welcome from "../components/Welcome";
import { useAsync } from "../lib/useAsync";
import Page, { Title } from "./Page";

export default function BriefingsList() {
  const { data, error, loading, reload } = useAsync(() => api.briefings(), []);
  const [latest, ...older] = data ?? [];

  return (
    <Page>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tech-label">Οι ενημερώσεις σου</div>
          <Title>Briefings</Title>
        </div>
        <Link to="/new" className="btn-primary hover:no-underline">+ Νέο briefing</Link>
      </header>
      {loading && !data && <Loading rows={3} />}
      {error && <ErrorBox error={error} onRetry={reload} />}
      {/* Onboarding only until the first briefing exists */}
      {data && data.length === 0 && <Welcome />}
      {latest && <FeaturedBriefing b={latest} />}
      {older.length > 0 && (
        <section className="flex flex-col gap-3" aria-labelledby="older-title">
          <h2 id="older-title" className="tech-label m-0 mt-2">Παλαιότερα</h2>
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {older.map((b, i) => <OlderRow key={b.id} b={b} i={i} />)}
          </ul>
        </section>
      )}
    </Page>
  );
}

function OlderRow({ b, i }: { b: BriefingSummary; i: number }) {
  return (
    <li className="rise" style={{ "--i": i + 2 } as React.CSSProperties}>
      <Link to={`/briefings/${b.id}`} className="card glow group flex items-center gap-4 p-3 pr-5 hover:no-underline max-sm:gap-3 max-sm:pr-3">
        <Thumb photos={b.cover?.image_url ? [{ image_url: b.cover.image_url }] : []} className="h-16 w-24 max-sm:h-14 max-sm:w-20" />
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="font-semibold text-ink-strong">{b.title}</span>
          {b.cover && <span className="truncate text-sm text-ink-soft">{b.cover.title}</span>}
          <span className="font-mono text-[11px] text-ink-muted">
            <span className="max-sm:hidden">{b.type === "scheduled" ? "Προγραμματισμένο" : "Χειροκίνητο"} · </span>{b.stats.events_count} γεγονότα · {b.stats.sources_count} πηγές
          </span>
        </span>
        <span className="text-xl text-ink-muted transition-transform group-hover:translate-x-1 group-hover:text-gold max-sm:hidden" aria-hidden>→</span>
      </Link>
    </li>
  );
}
