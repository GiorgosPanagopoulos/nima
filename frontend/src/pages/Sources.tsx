import { useState } from "react";
import { api } from "../api/client";
import type { IngestReport } from "../api/types";
import { ErrorBox, Loading } from "../components/Status";
import { hostOf } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import Page, { Title } from "./Page";

export default function Sources() {
  const { data, error, loading, reload } = useAsync(() => api.sources(), []);
  const [ingesting, setIngesting] = useState(false);
  const [result, setResult] = useState<IngestReport>();
  const [ingestErr, setIngestErr] = useState<Error>();

  const ingest = async () => {
    setIngesting(true);
    setResult(undefined);
    setIngestErr(undefined);
    try {
      const r = await api.ingest();
      setResult(r);
    } catch (e) {
      setIngestErr(e as Error);
    } finally {
      setIngesting(false);
    }
  };

  return (
    <Page>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <Title>Πηγές</Title>
        <button className="btn-primary" onClick={ingest} disabled={ingesting}>
          {ingesting ? "Συλλογή…" : "Συλλογή άρθρων τώρα"}
        </button>
      </header>
      {ingestErr && <ErrorBox error={ingestErr} />}
      {result && (
        <div className="card fade-in flex flex-wrap gap-x-6 gap-y-1 px-5 py-3 font-mono text-xs text-ink-soft">
          <span>Νέα άρθρα: {Object.values(result.sources).reduce((n, r) => n + r.new, 0)}</span>
          <span>Σφάλματα: {Object.values(result.sources).filter((r) => r.error).length}</span>
          <span>Παρακολουθούμενες με νέα: {result.follows.stories_updated}</span>
        </div>
      )}
      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={reload} />}
      {data && (
        <div className="card overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead className="text-xs text-ink-muted">
              <tr className="border-b border-line">
                <th className="px-5 py-3 font-medium">Μέσο</th>
                <th className="px-5 py-3 font-medium">Site</th>
                <th className="px-5 py-3 font-medium">Feed</th>
                <th className="px-5 py-3 font-medium">Γλώσσα</th>
                <th className="px-5 py-3 font-medium">Τελευταία συλλογή</th>
                <th className="px-5 py-3 font-medium">Κατάσταση</th>
              </tr>
            </thead>
            <tbody>
              {data.map((s) => (
                <tr key={s.id} className="border-b border-line transition-colors last:border-0 hover:bg-ink/[.03]">
                  <td className="px-5 py-3 font-semibold text-ink-strong">{s.name}</td>
                  <td className="px-5 py-3"><a href={s.url} target="_blank" rel="noopener noreferrer">{hostOf(s.url)}</a></td>
                  <td className="max-w-[320px] truncate px-5 py-3 text-ink-muted" title={s.feed_url}>{s.feed_url}</td>
                  <td className="px-5 py-3 font-mono text-xs uppercase text-ink-muted">{s.lang ?? "el"}</td>
                  <td className="px-5 py-3 font-mono text-xs">
                    {result?.sources[s.id] ? (
                      result.sources[s.id]!.error
                        ? <span className="text-high" title={result.sources[s.id]!.error!}>σφάλμα</span>
                        : <span className="text-ink-soft">+{result.sources[s.id]!.new} / {result.sources[s.id]!.fetched}</span>
                    ) : <span className="text-ink-muted">—</span>}
                  </td>
                  <td className="px-5 py-3">
                    <span className={`pill ${s.enabled ? "bg-fact-bg text-fact" : "bg-chip text-ink-muted"}`}>
                      {s.enabled ? "Ενεργή" : "Ανενεργή"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="m-0 text-[13px] text-ink-muted">Οι πηγές ορίζονται στο <code>sources.yaml</code>.</p>
    </Page>
  );
}
