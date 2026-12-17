import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router";
import { api, ApiError } from "../api/client";
import type { Briefing } from "../api/types";
import AiNotice from "../components/AiNotice";
import EmailButton from "../components/EmailButton";
import EventCard from "../components/EventCard";
import Hero from "../components/Hero";
import Insights from "../components/Insights";
import Mosaic from "../components/Mosaic";
import StatTile from "../components/StatTile";
import { ErrorBox, Loading } from "../components/Status";
import { fmtDateTime, hoursBetween } from "../lib/format";
import { Icon, TopicIcon } from "../lib/icons";
import { eventAnchor as anchor, rankedEvents } from "../lib/rank";
import { useAsync } from "../lib/useAsync";
import NotFound from "./NotFound";
import Page from "./Page";

const ALL = "__all__";

export default function BriefingDetail() {
  const { id = "" } = useParams();
  const { data, error, loading, reload, setData } = useAsync(() => api.briefing(id), [id]);
  if (error instanceof ApiError && error.status === 404) return <NotFound message="Αυτό το briefing δεν υπάρχει ή έχει διαγραφεί." />;

  return (
    <Page>
      {loading && !data && <Loading rows={4} />}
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
  const top = rankedEvents(b)[0];
  // Links from the briefings list point at a story (#ev-1-0)
  useEffect(() => {
    const id = decodeURIComponent(location.hash.slice(1));
    if (id) requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView({ block: "start" }));
  }, [b.id]);
  const openTop = () => {
    if (!top) return;
    setTab(ALL);
    requestAnimationFrame(() => document.getElementById(anchor(top.si, top.ei))?.scrollIntoView({ block: "start" }));
  };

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
          <div className="tech-label flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className="live-dot" />
            {b.type === "scheduled" ? "Προγραμματισμένο" : "Χειροκίνητο"} · {fmtDateTime(b.created_at)} ·
            {" "}{hoursBetween(b.period_from, b.period_to)}h · {b.llm_model}
          </div>
          <h1 className="m-0 mt-2 bg-gradient-to-r from-ink-strong via-ink-strong to-accent bg-clip-text text-[32px] font-bold text-transparent">{b.title}</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <a href={api.htmlUrl(b.id)} target="_blank" rel="noopener" className="btn-secondary hover:no-underline" title="Έκδοση για εκτύπωση">
            <Icon name="print" className="size-4" /> Εκτύπωση
          </a>
          <EmailButton briefingId={b.id} />
          <Link to="/new" className="btn-primary hover:no-underline">Νέο briefing</Link>
        </div>
      </header>

      <AiNotice model={b.llm_model} />
      {top && <Hero event={top.e} topicId={top.s.topic_id} topicName={top.s.topic_name} onOpen={openTop} />}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile i={0} label="Άρθρα" value={b.stats.articles_count} />
        <StatTile i={1} label="Γεγονότα" value={b.stats.events_count} />
        <StatTile i={2} label="Πηγές" value={b.stats.sources_count} />
        <StatTile i={3} label="Υψηλής σημασίας" value={high} accent={high > 0} />
      </div>

      <Insights b={b} />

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
            <h2 id={`sec-${s.topic_id}`} className="m-0 mt-2 flex items-center gap-3 text-xl font-semibold text-ink-strong">
              <span className="flex size-9 items-center justify-center rounded-lg border border-accent/40 bg-accent/10 text-accent">
                <TopicIcon id={s.topic_id} className="size-5" />
              </span>
              {s.topic_name}
              <span className="font-mono text-sm font-normal text-ink-muted">{String(s.events.length).padStart(2, "0")}</span>
              <span className="h-px flex-1 bg-gradient-to-r from-accent/60 to-transparent" />
            </h2>
            <Mosaic events={s.events} anchor={(ei) => anchor(si, ei)} />
            {s.events.map((e, ei) => (
              <div key={`${b.id}-${si}-${ei}`} id={anchor(si, ei)} className="scroll-mt-20">
              <EventCard
                briefingId={b.id}
                section={si}
                event={e}
                topicId={s.topic_id}
                index={ei}
                defaultOpen={ei === 0}
                onRegenerateShare={regenerate(si, ei)}
              />
              </div>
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
      className={`h-9 rounded-full px-3.5 text-sm transition-all duration-300 ${
        active ? "bg-accent text-bg shadow-[0_0_20px_-4px_color-mix(in_oklab,var(--color-accent)_60%,transparent)]" : "border border-line-strong bg-card text-ink hover:-translate-y-0.5 hover:border-accent/50"
      }`}
    >
      {children}
    </button>
  );
}
