import { Link } from "react-router";
import { api } from "../api/client";
import { Empty, ErrorBox, Loading } from "../components/Status";
import Welcome from "../components/Welcome";
import { fmtDateTime } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import Page, { Title } from "./Page";

export default function BriefingsList() {
  const { data, error, loading, reload } = useAsync(() => api.briefings(), []);

  return (
    <Page>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tech-label">Οι ενημερώσεις σου</div>
          <Title>Briefings</Title>
        </div>
        <Link to="/new" className="btn-primary hover:no-underline">+ Νέο briefing</Link>
      </header>
      <Welcome />
      {loading && <Loading rows={3} />}
      {error && <ErrorBox error={error} onRetry={reload} />}
      {data && data.length === 0 && (
        <Empty>Δεν υπάρχουν briefings ακόμα. <Link to="/new">Δημιούργησε το πρώτο</Link>.</Empty>
      )}
      {data && data.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-3 p-0">
          {data.map((b, i) => (
            <li key={b.id} className="rise" style={{ "--i": i } as React.CSSProperties}>
              <Link
                to={`/briefings/${b.id}`}
                className="card glow flex flex-wrap items-center justify-between gap-3 px-6 py-4 hover:no-underline max-sm:px-4"
              >
                <div className="flex flex-col gap-1">
                  <span className="text-lg font-semibold text-ink-strong">{b.title}</span>
                  <span className="text-[13px] text-ink-muted">
                    {b.type === "scheduled" ? "Προγραμματισμένο" : "Χειροκίνητο"} · {fmtDateTime(b.created_at)}
                  </span>
                </div>
                <span className="flex gap-4 font-mono text-xs text-ink-soft">
                  <span><b className="text-base text-ink-strong">{b.stats.events_count}</b> γεγονότα</span>
                  <span><b className="text-base text-ink-strong">{b.stats.sources_count}</b> πηγές</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Page>
  );
}
