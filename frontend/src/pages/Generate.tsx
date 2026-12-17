import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { api } from "../api/client";
import type { BriefingJob, JobStage } from "../api/types";
import { ErrorBox, Loading } from "../components/Status";
import { dismissJob, friendlyError, friendlyStatus, startJob, useBriefingJob } from "../lib/briefingJob";
import { isDebug } from "../lib/debug";
import { TopicIcon } from "../lib/icons";
import { useAsync } from "../lib/useAsync";
import Page, { Title } from "./Page";

const PERIODS = [
  { h: 12, label: "12 ώρες" },
  { h: 24, label: "24 ώρες" },
  { h: 48, label: "48 ώρες" },
  { h: 168, label: "Εβδομάδα" },
];
// Technical pipeline stages, shown only in debug mode (?debug=1)
const STAGES: [JobStage, string][] = [
  ["collect", "Συλλογή άρθρων"],
  ["embed", "Embeddings"],
  ["group", "Θεματικές & ομαδοποίηση γεγονότων"],
  ["write", "Σύνθεση με AI"],
  ["save", "Αποθήκευση"],
];

export default function Generate() {
  const nav = useNavigate();
  const data = useAsync(() => Promise.all([api.topics(), api.preferences()]), []);
  const [hours, setHours] = useState(24);
  const [selected, setSelected] = useState<Set<string>>();
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<Error>();
  const { job, finished, lost } = useBriefingJob();
  const debug = isDebug();
  const running = starting || !!job;

  // The job ended while this page is open: open the briefing, or show what went wrong
  useEffect(() => {
    if (lost) {
      dismissJob();
      setError(new Error("Η δημιουργία διακόπηκε. Δοκίμασε ξανά."));
    }
    if (!finished) return;
    dismissJob();
    if (finished.status === "done" && finished.briefing_id) nav(`/briefings/${finished.briefing_id}`);
    else setError(new Error(debug ? (finished.error ?? "unknown error") : friendlyError(finished.error)));
  }, [finished, lost, nav, debug]);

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
    setStarting(true);
    setError(undefined);
    try {
      startJob(await api.generate(hours, [...sel]));
    } catch (err) {
      setError(err as Error);
    } finally {
      setStarting(false);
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
                className="absolute top-1 bottom-1 left-1 rounded-lg bg-accent transition-transform duration-300 ease-out"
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
                      on ? "border-accent bg-accent/15 text-ink shadow-[0_0_14px_-4px_color-mix(in_oklab,var(--color-accent)_60%,transparent)]" : "border-line-strong bg-card text-ink-muted hover:text-ink"
                    }`}
                  >
                    <TopicIcon id={t.id} className={`size-4 ${on ? "text-accent" : ""}`} />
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
          {job && <Progress job={job} debug={debug} />}
          <Recent />
        </aside>
      </div>
    </Page>
  );
}

function Progress({ job, debug }: { job: BriefingJob; debug: boolean }) {
  const { title, detail } = friendlyStatus(job);
  return (
    <section className="card rise relative overflow-hidden p-5" aria-live="polite">
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="m-0 text-base font-semibold text-ink-strong">{title}</h2>
        <span className="font-mono text-sm text-accent tabular-nums">{job.percent}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-chip" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={job.percent} aria-label="Πρόοδος">
        <div className="relative h-full overflow-hidden rounded-full bg-accent transition-[width] duration-700 ease-out" style={{ width: `${Math.max(job.percent, 3)}%` }}>
          <div className="absolute inset-0 w-1/3 animate-[nima-scan_1.6s_ease-in-out_infinite] bg-gradient-to-r from-transparent via-white/40 to-transparent" />
        </div>
      </div>
      {detail && <p className="mb-0 mt-2 text-sm text-ink-soft">{detail}</p>}
      <p className="mb-0 mt-4 text-xs text-ink-muted">Μπορείς να φύγεις από τη σελίδα. Θα σε ειδοποιήσουμε μόλις είναι έτοιμο.</p>
      {debug && <DebugStages job={job} />}
    </section>
  );
}

function DebugStages({ job }: { job: BriefingJob }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const sec = Math.max(0, Math.round(now / 1000 - (job.started_at ?? job.created_at)));
  const active = STAGES.findIndex(([k]) => k === job.stage);
  return (
    <div className="mt-4 border-t border-line pt-4">
      <div className="tech-label mb-3 flex justify-between">
        <span>Debug · {job.status}</span>
        <span className="tabular-nums">{String(Math.floor(sec / 60)).padStart(2, "0")}:{String(sec % 60).padStart(2, "0")}</span>
      </div>
      <ol className="m-0 flex list-none flex-col gap-2 p-0 font-mono text-xs">
        {STAGES.map(([k, label], i) => (
          <li key={k} className={i < active ? "text-ink-soft" : i === active ? "font-semibold text-accent" : "text-ink-muted/60"}>
            {i < active ? "✓" : i === active ? "›" : "·"} {label}
            {k === "embed" && job.articles > 0 && ` · ${job.articles} άρθρα`}
            {k === "write" && job.events_total > 0 && ` · ${job.events_done}/${job.events_total} γεγονότα`}
          </li>
        ))}
      </ol>
      <div className="mt-2 font-mono text-[11px] text-ink-muted">job {job.id}</div>
    </div>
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
