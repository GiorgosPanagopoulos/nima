import { api } from "../api/client";
import { ErrorBox, Loading } from "../components/Status";
import { useAsync } from "../lib/useAsync";
import Page, { Title } from "./Page";

export default function Topics() {
  const { data, error, loading, reload } = useAsync(() => api.topics(), []);
  return (
    <Page>
      <Title>Θεματικές</Title>
      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={reload} />}
      <div className="grid gap-3 md:grid-cols-2">
        {data?.map((t) => (
          <article key={t.id} className="card flex flex-col gap-2 p-5">
            <h2 className="m-0 text-base font-semibold text-ink-strong">{t.name}</h2>
            <p className="m-0 text-sm leading-relaxed text-ink-soft">{t.description}</p>
            {t.keywords.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {t.keywords.map((k) => <span key={k} className="pill bg-chip font-medium text-ink-soft">{k}</span>)}
              </div>
            )}
          </article>
        ))}
      </div>
      <p className="m-0 text-[13px] text-ink-muted">Οι θεματικές ορίζονται στο <code>topics.yaml</code>.</p>
    </Page>
  );
}
