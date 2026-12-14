import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { api } from "../api/client";
import { ErrorBox, Loading } from "../components/Status";
import { useAsync } from "../lib/useAsync";
import Page, { Title } from "./Page";

const PERIODS = [
  { h: 24, label: "Τελευταίες 24 ώρες" },
  { h: 48, label: "48 ώρες" },
  { h: 72, label: "72 ώρες" },
  { h: 168, label: "Εβδομάδα" },
];
const DEFAULT_TOPICS = ["greek-turkish", "defence", "east-med-naval", "energy"];
const LS_KEY = "nima.generate";

interface Saved { hours: number; topics: string[] }
const load = (): Saved | null => {
  try { return JSON.parse(localStorage.getItem(LS_KEY) ?? "null"); } catch { return null; }
};

export default function Generate() {
  const nav = useNavigate();
  const topics = useAsync(() => api.topics(), []);
  const saved = load();
  const [hours, setHours] = useState(saved?.hours ?? 24);
  const [selected, setSelected] = useState<Set<string>>(new Set(saved?.topics ?? DEFAULT_TOPICS));
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<Error>();

  // Drop saved ids that no longer exist in topics.yaml
  useEffect(() => {
    if (topics.data) setSelected((s) => new Set([...s].filter((id) => topics.data!.some((t) => t.id === id))));
  }, [topics.data]);

  const toggle = (id: string) =>
    setSelected((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id); else n.add(id);
      return n;
    });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setError(undefined);
    const ids = [...selected];
    localStorage.setItem(LS_KEY, JSON.stringify({ hours, topics: ids } satisfies Saved));
    try {
      const r = await api.generate(hours, ids);
      nav(`/briefings/${r.id}`);
    } catch (err) {
      setError(err as Error);
      setRunning(false);
    }
  };

  const all = topics.data ?? [];
  const allOn = all.length > 0 && all.every((t) => selected.has(t.id));

  return (
    <Page wide>
      <Title>Νέο briefing</Title>
      <div className="flex flex-wrap items-start gap-6">
        <form onSubmit={submit} className="card flex min-w-0 flex-[3_1_480px] flex-col gap-[22px] p-6">
          <fieldset className="m-0 border-0 p-0" disabled={running}>
            <legend className="mb-2.5 text-sm font-bold text-ink-strong">Περίοδος</legend>
            <div className="flex flex-wrap gap-2">
              {PERIODS.map((p) => (
                <label
                  key={p.h}
                  className={`flex h-11 cursor-pointer items-center gap-2 rounded-lg px-3.5 text-sm ${
                    hours === p.h ? "border-2 border-gold" : "border border-line-strong hover:border-ink-muted"
                  }`}
                >
                  <input type="radio" name="period" checked={hours === p.h} onChange={() => setHours(p.h)} />
                  {p.label}
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset className="m-0 border-0 p-0" disabled={running}>
            <legend className="mb-2.5 flex w-full items-center gap-3 text-sm font-bold text-ink-strong">
              <span>
                Θεματικές <span className="font-normal text-ink-muted">· {selected.size} επιλεγμένες</span>
              </span>
              {all.length > 0 && (
                <button
                  type="button"
                  className="text-xs font-normal text-link hover:text-link-hover"
                  onClick={() => setSelected(allOn ? new Set() : new Set(all.map((t) => t.id)))}
                >
                  {allOn ? "Καμία" : "Όλες"}
                </button>
              )}
            </legend>
            {topics.loading && <Loading />}
            {topics.error && <ErrorBox error={topics.error} onRetry={topics.reload} />}
            <div className="grid gap-x-4 gap-y-2.5 text-sm sm:grid-cols-2">
              {all.map((t) => (
                <label key={t.id} className="flex min-h-8 cursor-pointer items-center gap-2.5" title={t.description}>
                  <input type="checkbox" checked={selected.has(t.id)} onChange={() => toggle(t.id)} />
                  {t.name}
                </label>
              ))}
            </div>
          </fieldset>

          {error && <ErrorBox error={error} />}

          <div className="flex flex-wrap items-center gap-3 border-t border-line pt-[18px]">
            <button type="submit" className="btn-primary h-12 px-[22px] text-[15px]" disabled={running || selected.size === 0}>
              {running ? "Δημιουργία…" : "Δημιουργία briefing"}
            </button>
            {selected.size === 0 && <span className="text-[13px] text-ink-muted">Επίλεξε τουλάχιστον μία θεματική.</span>}
          </div>
        </form>

        <aside className="flex min-w-0 flex-[2_1_320px] flex-col gap-4">
          {running && <Progress />}
          <Recent />
        </aside>
      </div>
    </Page>
  );
}

// Generation is a single synchronous request; show elapsed time until a job API exists.
function Progress() {
  const [sec, setSec] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setSec((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, []);
  return (
    <section className="card p-5" aria-live="polite">
      <h2 className="m-0 mb-3.5 text-base font-semibold text-ink-strong">Σε εξέλιξη</h2>
      <div className="flex items-center gap-2.5 text-sm font-semibold">
        <span className="size-[22px] animate-spin rounded-full border-[3px] border-line-strong border-t-gold" aria-hidden />
        Ομαδοποίηση και σύνθεση · {sec}s
      </div>
      <p className="mb-0 mt-3 text-[13px] text-ink-muted">
        Μία κλήση LLM ανά γεγονός. Με τοπικό μοντέλο μπορεί να πάρει μερικά λεπτά.
      </p>
      <div className="mt-3.5 h-2 overflow-hidden rounded-full bg-chip">
        <div className="h-2 w-1/3 animate-[nima-indet_1.4s_ease-in-out_infinite] rounded-full bg-gold" />
      </div>
    </section>
  );
}

function Recent() {
  const { data, error } = useAsync(() => api.briefings(5), []);
  return (
    <section className="card p-5">
      <h2 className="m-0 mb-3 text-base font-semibold text-ink-strong">Πρόσφατα</h2>
      {error && <div className="text-sm text-high">{error.message}</div>}
      {data?.length === 0 && <div className="text-sm text-ink-muted">Κανένα ακόμα.</div>}
      <ul className="m-0 flex list-none flex-col gap-2.5 p-0 text-sm">
        {data?.map((b) => (
          <li key={b.id}>
            <Link to={`/briefings/${b.id}`}>{b.title}</Link>{" "}
            <span className="text-ink-muted">· {b.stats.events_count} γεγονότα</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
