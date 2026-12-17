import { useState } from "react";
import { api } from "../api/client";
import type { IngestReport } from "../api/types";
import { ErrorBox, Loading } from "../components/Status";
import { hostOf } from "../lib/format";
import { DEV } from "../lib/config";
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
        <div className="card overflow-hidden">
          <table className="w-full table-fixed border-collapse text-left text-sm">
            <thead className="text-xs text-ink-muted">
              <tr className="border-b border-line">
                <th className="w-[20%] px-5 py-3 font-medium max-sm:w-auto max-sm:px-4">Μέσο</th>
                <th className="w-[20%] px-5 py-3 font-medium max-sm:w-auto max-sm:px-4">Site</th>
                <th className="px-5 py-3 font-medium max-md:hidden">Feed</th>
                <th className="w-20 px-5 py-3 font-medium max-lg:hidden">Γλώσσα</th>
                <th className="w-32 px-5 py-3 font-medium max-sm:hidden">Τελευταία συλλογή</th>
                <th className="w-28 px-5 py-3 font-medium max-sm:w-[7.5rem] max-sm:px-4">Κατάσταση</th>
              </tr>
            </thead>
            <tbody>
              {data.map((s) => (
                <tr key={s.id} className="border-b border-line transition-colors last:border-0 hover:bg-ink/[.03]">
                  <td className="truncate px-5 py-3 font-semibold max-sm:px-4 text-ink-strong" title={s.name}>{s.name}</td>
                  <td className="truncate px-5 py-3 max-sm:px-4"><a href={s.url} target="_blank" rel="noopener noreferrer">{hostOf(s.url)}</a></td>
                  <td className="truncate px-5 py-3 text-ink-muted max-md:hidden" title={s.feed_url}>
                    <a href={s.feed_url} target="_blank" rel="noopener noreferrer" className="text-ink-muted">{feedLabel(s.feed_url)}</a>
                  </td>
                  <td className="px-5 py-3 font-mono text-xs uppercase max-lg:hidden text-ink-muted">{s.lang ?? "el"}</td>
                  <td className="px-5 py-3 font-mono text-xs max-sm:hidden">
                    {result?.sources[s.id] ? (
                      result.sources[s.id]!.error
                        ? <span className="text-high" title={result.sources[s.id]!.error!}>σφάλμα</span>
                        : <span className="text-ink-soft">+{result.sources[s.id]!.new} / {result.sources[s.id]!.fetched}</span>
                    ) : <span className="text-ink-muted">—</span>}
                  </td>
                  <td className="px-5 py-3 max-sm:px-4">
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
      {DEV && <p className="m-0 text-[13px] text-ink-muted">Οι πηγές ορίζονται στο <code>sources.yaml</code>.</p>}
    </Page>
  );
}

// Path only: the host is already in the Site column.
function feedLabel(url: string) {
  try {
    const u = new URL(url);
    return (u.pathname + u.search).replace(/^\/$/, "") || u.host;
  } catch {
    return url;
  }
}
