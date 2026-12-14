import { Link } from "react-router";
import { api } from "../api/client";
import { Empty, ErrorBox, Loading } from "../components/Status";
import { fmtDateTime } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import Page, { Title } from "./Page";

export default function BriefingsList() {
  const { data, error, loading, reload } = useAsync(() => api.briefings(), []);

  return (
    <Page>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <Title>Briefings</Title>
        <Link to="/new" className="btn-primary hover:no-underline">Νέο briefing</Link>
      </header>
      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={reload} />}
      {data && data.length === 0 && (
        <Empty>Δεν υπάρχουν briefings ακόμα. <Link to="/new">Δημιούργησε το πρώτο</Link>.</Empty>
      )}
      {data && data.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-3 p-0">
          {data.map((b) => (
            <li key={b.id}>
              <Link
                to={`/briefings/${b.id}`}
                className="card flex flex-wrap items-center justify-between gap-3 px-6 py-4 hover:border-line-strong hover:no-underline"
              >
                <div className="flex flex-col gap-1">
                  <span className="text-lg font-semibold text-ink-strong">{b.title}</span>
                  <span className="text-[13px] text-ink-muted">
                    {b.type === "scheduled" ? "Προγραμματισμένο" : "Χειροκίνητο"} · {fmtDateTime(b.created_at)}
                  </span>
                </div>
                <span className="text-sm text-ink-soft">
                  {b.stats.events_count} γεγονότα · {b.stats.articles_count} άρθρα · {b.stats.sources_count} πηγές
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Page>
  );
}
