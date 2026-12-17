import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { api } from "../api/client";
import { ErrorBox, Loading } from "../components/Status";
import { TopicIcon } from "../lib/icons";
import { useAsync } from "../lib/useAsync";
import Page, { Title } from "./Page";

const PERIODS = [
  { h: 12, label: "12 ώρες" },
  { h: 24, label: "24 ώρες" },
  { h: 48, label: "48 ώρες" },
  { h: 168, label: "Εβδομάδα" },
];
const STAGES = ["Συλλογή άρθρων", "Embeddings", "Ομαδοποίηση γεγονότων", "Σύνθεση με AI", "Έλεγχος παραπομπών"];

export default function Generate() {
  const nav = useNavigate();
  const data = useAsync(() => Promise.all([api.topics(), api.preferences()]), []);
  const [hours, setHours] = useState(24);
  const [selected, setSelected] = useState<Set<string>>();
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<Error>();

  // Default selection: the topics the user follows
  useEffect(() => {
    if (data.data && !selected) setSelected(new Set(data.data[1].topic_ids));
  }, [data.data, selected]);

  const all = data.data?.[0] ?? [];
  const sel = selected ?? new Set<string>();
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
    try {
      const r = await api.generate(hours, [...sel]);
      nav(`/briefings/${r.id}`);
    } catch (err) {
      setError(err as Error);
      setRunning(false);
    }
  };

  return (
    <Page wide>
      <div>
        <div className="tech-label">Ανάλυση ειδήσεων κατά παραγγελία</div>
        <Title>Νέο briefing</Title>
      </div>
      <div className="flex flex-wrap items-start gap-6">
        <form onSubmit={submit} className="card rise flex min-w-0 flex-[3_1_480px] flex-col gap-6 p-6 max-sm:p-4">
          <fieldset className="m-0 border-0 p-0" disabled={running}>
            <legend className="tech-label mb-3">Περίοδος</legend>
            <div className="relative grid grid-cols-4 rounded-xl border border-line-strong bg-bg p-1">
              <span
                className="absolute top-1 bottom-1 left-1 rounded-lg bg-gold transition-transform duration-300 ease-out"
                style={{ width: "calc((100% - 8px) / 4)", transform: `translateX(${PERIODS.findIndex((p) => p.h === hours) * 100}%)` }}
                aria-hidden
              />
              {PERIODS.map((p) => (
                <label key={p.h} className={`relative z-10 flex h-10 cursor-pointer items-center justify-center text-sm font-medium transition-colors ${hours === p.h ? "text-bg" : "text-ink-soft hover:text-ink"}`}>
                  <input type="radio" name="period" className="sr-only" checked={hours === p.h} onChange={() => setHours(p.h)} />
                  {p.label}
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset className="m-0 border-0 p-0" disabled={running}>
            <legend className="mb-3 flex w-full items-center gap-3">
              <span className="tech-label">Θεματικές · {sel.size}</span>
              {all.length > 0 && (
                <button type="button" className="font-mono text-xs text-link hover:text-link-hover"
                  onClick={() => setSelected(sel.size === all.length ? new Set() : new Set(all.map((t) => t.id)))}>
                  {sel.size === all.length ? "Καμία" : "Όλες"}
                </button>
              )}
            </legend>
            {data.loading && <Loading rows={2} />}
            {data.error && <ErrorBox error={data.error} onRetry={data.reload} />}
            <div className="flex flex-wrap gap-2">
              {all.map((t, i) => {
                const on = sel.has(t.id);
                return (
                  <button
                    key={t.id}
                    type="button"
                    aria-pressed={on}
                    title={t.description}
                    onClick={() => toggle(t.id)}
                    style={{ "--i": i } as React.CSSProperties}
                    className={`rise inline-flex h-10 items-center gap-2 rounded-full border px-3.5 text-sm transition-all duration-200 hover:-translate-y-0.5 ${
                      on ? "border-gold bg-gold/15 text-ink shadow-[0_0_14px_-4px_rgb(201_162_39/.6)]" : "border-line-strong bg-card text-ink-muted hover:text-ink"
                    }`}
                  >
                    <TopicIcon id={t.id} className={`size-4 ${on ? "text-gold" : ""}`} />
                    {t.name}
                  </button>
                );
              })}
            </div>
          </fieldset>

          {error && <ErrorBox error={error} />}

          <div className="flex flex-wrap items-center gap-3 border-t border-line pt-5">
            <button type="submit" className="btn-primary h-12 px-6 text-[15px]" disabled={running || sel.size === 0}>
              {running ? "Δημιουργία…" : "Δημιουργία briefing"}
            </button>
            {sel.size === 0 && <span className="text-[13px] text-ink-muted">Επίλεξε τουλάχιστον μία θεματική.</span>}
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

// Generation is one synchronous request: show the pipeline stages as an animated sequence plus elapsed time.
function Progress() {
  const [sec, setSec] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setSec((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, []);
  const active = Math.min(STAGES.length - 1, Math.floor(sec / 4));
  return (
    <section className="card rise relative overflow-hidden p-5" aria-live="polite">
      <div className="absolute inset-x-0 top-0 h-0.5 overflow-hidden bg-chip">
        <div className="h-full w-1/4 animate-[nima-scan_1.6s_ease-in-out_infinite] bg-gradient-to-r from-transparent via-gold to-transparent" />
      </div>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="m-0 text-base font-semibold text-ink-strong">Σε εξέλιξη</h2>
        <span className="font-mono text-sm text-gold tabular-nums">{String(Math.floor(sec / 60)).padStart(2, "0")}:{String(sec % 60).padStart(2, "0")}</span>
      </div>
      <ol className="m-0 flex list-none flex-col gap-3 p-0 text-sm">
        {STAGES.map((s, i) => (
          <li key={s} className={`flex items-center gap-3 transition-colors duration-500 ${i < active ? "text-ink-soft" : i === active ? "font-semibold text-ink" : "text-ink-muted/60"}`}>
            <span className={`flex size-5 items-center justify-center rounded-full border-2 transition-all duration-500 ${
              i < active ? "border-ok bg-ok" : i === active ? "animate-spin border-line-strong border-t-gold" : "border-line-strong"
            }`}>
              {i < active && <svg viewBox="0 0 24 24" className="size-3 text-white" fill="none" stroke="currentColor" strokeWidth={3} aria-hidden><path d="M5 12l5 5 9-10" /></svg>}
            </span>
            {s}
          </li>
        ))}
      </ol>
      <p className="mb-0 mt-4 text-xs text-ink-muted">Ενδεικτικά στάδια. Μία κλήση LLM ανά γεγονός, με τοπικό μοντέλο μπορεί να πάρει λίγα λεπτά.</p>
    </section>
  );
}

function Recent() {
  const { data, error } = useAsync(() => api.briefings(5), []);
  return (
    <section className="card rise p-5" style={{ "--i": 1 } as React.CSSProperties}>
      <h2 className="tech-label m-0 mb-3">Πρόσφατα</h2>
      {error && <div className="text-sm text-high">{error.message}</div>}
      {data?.length === 0 && <div className="text-sm text-ink-muted">Κανένα ακόμα.</div>}
      <ul className="m-0 flex list-none flex-col gap-2.5 p-0 text-sm">
        {data?.map((b) => (
          <li key={b.id} className="flex items-center justify-between gap-2">
            <Link to={`/briefings/${b.id}`}>{b.title}</Link>
            <span className="font-mono text-xs text-ink-muted">{b.stats.events_count} γεγ.</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
