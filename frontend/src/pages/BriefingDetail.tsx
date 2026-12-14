import { useMemo, useState } from "react";
import { Link, useParams } from "react-router";
import { api } from "../api/client";
import type { Briefing } from "../api/types";
import AiNotice from "../components/AiNotice";
import EventCard from "../components/EventCard";
import StatTile from "../components/StatTile";
import { ErrorBox, Loading } from "../components/Status";
import { fmtDateTime, hoursBetween } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import Page from "./Page";

const ALL = "__all__";

export default function BriefingDetail() {
  const { id = "" } = useParams();
  const { data, error, loading, reload, setData } = useAsync(() => api.briefing(id), [id]);

  return (
    <Page>
      {loading && !data && <Loading />}
      {error && <ErrorBox error={error} onRetry={reload} />}
      {data && <BriefingView b={data} onChange={setData} />}
    </Page>
  );
}

function BriefingView({ b, onChange }: { b: Briefing; onChange: (b: Briefing) => void }) {
  const [tab, setTab] = useState(ALL);
  const high = useMemo(
    () => new Set(b.sections.flatMap((s) => s.events).filter((e) => e.synthesis.importance === "high").map((e) => e.synthesis.title)).size,
    [b],
  );
  const shown = tab === ALL ? b.sections : b.sections.filter((s) => s.topic_id === tab);

  const regenerate = (si: number, ei: number) => async () => {
    const share = await api.regenerateShare(b.id, si, ei);
    onChange({
      ...b,
      sections: b.sections.map((s, i) =>
        i !== si ? s : { ...s, events: s.events.map((e, j) => (j !== ei ? e : { ...e, share })) },
      ),
    });
  };

  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-[13px] font-medium text-ink-muted">
            {b.type === "scheduled" ? "Προγραμματισμένο" : "Χειροκίνητο"} briefing · {fmtDateTime(b.created_at)} ·
            Περίοδος {hoursBetween(b.period_from, b.period_to)} ωρών · AI: {b.llm_model}
          </div>
          <h1 className="m-0 mt-1 text-[32px] font-bold text-ink-strong">{b.title}</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <a href={api.htmlUrl(b.id)} target="_blank" rel="noopener" className="btn-secondary hover:no-underline">
            Έκδοση για εκτύπωση
          </a>
          <Link to="/new" className="btn-primary hover:no-underline">Νέο briefing</Link>
        </div>
      </header>

      <AiNotice model={b.llm_model} />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile label="Άρθρα" value={b.stats.articles_count} />
        <StatTile label="Γεγονότα" value={b.stats.events_count} />
        <StatTile label="Πηγές" value={b.stats.sources_count} />
        <StatTile label="Υψηλής σημασίας" value={high} accent={high > 0} />
      </div>

      {b.sections.length > 1 && (
        <div role="tablist" aria-label="Θεματικές" className="flex flex-wrap gap-2">
          <TabBtn active={tab === ALL} onClick={() => setTab(ALL)}>Όλες</TabBtn>
          {b.sections.map((s) => (
            <TabBtn key={s.topic_id} active={tab === s.topic_id} onClick={() => setTab(s.topic_id)}>
              {s.topic_name} · {s.events.length}
            </TabBtn>
          ))}
        </div>
      )}

      {b.sections.length === 0 && (
        <div className="card px-6 py-10 text-center text-ink-muted">Δεν βρέθηκαν γεγονότα για τις επιλεγμένες θεματικές.</div>
      )}

      {shown.map((s) => {
        const si = b.sections.indexOf(s);
        return (
          <section key={s.topic_id} className="flex flex-col gap-4" aria-labelledby={`sec-${s.topic_id}`}>
            <h2 id={`sec-${s.topic_id}`} className="m-0 mt-2 border-b-2 border-gold pb-2 text-xl font-semibold text-ink-strong">
              {s.topic_name}
            </h2>
            {s.events.map((e, ei) => (
              <EventCard
                key={`${b.id}-${si}-${ei}`}
                event={e}
                defaultOpen={ei === 0}
                onRegenerateShare={regenerate(si, ei)}
              />
            ))}
          </section>
        );
      })}

      {b.errors.length > 0 && (
        <details className="card px-6 py-4">
          <summary className="cursor-pointer text-sm font-semibold text-high">Σφάλματα σύνθεσης · {b.errors.length}</summary>
          <ul className="mb-0 mt-2 text-sm text-ink-soft">
            {b.errors.map((e, i) => <li key={i}>{e}</li>)}
          </ul>
        </details>
      )}
    </>
  );
}

function TabBtn({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      role="tab"
      aria-selected={active}
      onClick={onClick}
      className={`h-9 rounded-full px-3.5 text-sm ${
        active ? "bg-gold text-bg" : "border border-line-strong bg-card text-ink hover:bg-chip"
      }`}
    >
      {children}
    </button>
  );
}
