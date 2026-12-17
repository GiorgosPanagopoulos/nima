import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { EmailPrefs } from "../api/types";
import PushCard from "../components/PushCard";
import { useAuth } from "../lib/auth";
import { ErrorBox, Loading, SaveBadge, Toggle } from "../components/Status";
import { TopicIcon } from "../lib/icons";
import { DEV, useConfig } from "../lib/config";
import { useAsync } from "../lib/useAsync";
import { usePrefs } from "../lib/usePrefs";
import Page, { Title } from "./Page";

const EMAIL_RE = /^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+$/;

export default function Notifications() {
  const cfg = useConfig();
  const topics = useAsync(() => api.topics(), []);
  const { prefs, error, save, update } = usePrefs();
  const { user } = useAuth();
  const [draft, setDraft] = useState("");
  const [draftErr, setDraftErr] = useState<string>();
  const [run, setRun] = useState<{ busy: boolean; msg?: string; ok?: boolean }>({ busy: false });

  if (!prefs) return <Page><Title>Ειδοποιήσεις</Title>{error ? <ErrorBox error={error} /> : <Loading rows={3} />}</Page>;

  const e = prefs.email;
  const set = (patch: Partial<EmailPrefs>) => update((p) => ({ ...p, email: { ...p.email, ...patch } }));
  const custom = e.topic_ids !== null;
  const emailTopics = new Set(e.topic_ids ?? prefs.topic_ids);

  const addRecipient = () => {
    const list = draft.split(/[,;\s]+/).filter(Boolean);
    const bad = list.find((x) => !EMAIL_RE.test(x));
    if (bad) { setDraftErr(`Μη έγκυρο email: ${bad}`); return; }
    set({ recipients: [...new Set([...e.recipients, ...list])] });
    setDraft("");
    setDraftErr(undefined);
  };

  const runNow = async () => {
    setRun({ busy: true });
    try {
      const r = await api.runDigest();
      setRun({ busy: false, ok: r.sent, msg: r.sent ? `Στάλθηκε${r.recipients ? ` σε ${r.recipients} παραλήπτες` : ""}${r.push?.sent ? ` και σε ${r.push.sent} συσκευές` : ""}.` : r.reason === "nothing to report" ? "Δεν υπήρχαν ειδήσεις για αποστολή." : (r.reason ?? "Δεν στάλθηκε.") });
    } catch (err) {
      setRun({ busy: false, ok: false, msg: (err as Error).message });
    }
  };

  const smtpOk = cfg.data?.email_configured;
  const pushOk = cfg.data?.push_configured;
  const emailReady = !!smtpOk && e.recipients.length > 0;
  // Scheduled briefings can go out by email or push; "send now" needs a working channel.
  const canDeliver = !!smtpOk || !!pushOk;
  const canSendNow = emailReady || !!pushOk;
  const sendNowHint = !smtpOk ? "Δεν υπάρχει ρυθμισμένο email ή push." : "Πρόσθεσε πρώτα παραλήπτη.";

  return (
    <Page>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tech-label">Briefing με email και ειδοποιήσεις</div>
          <Title>Ειδοποιήσεις</Title>
        </div>
        <SaveBadge state={save} />
      </header>
      {error && <ErrorBox error={error} />}

      {cfg.data && <PushCard prefs={prefs} configured={cfg.data.push_configured} update={update} />}

      {cfg.data && !smtpOk && (
        <div className="fade-in rounded-lg border border-warn-line bg-warn-bg px-4 py-3 text-sm text-warn">
          Η αποστολή email δεν έχει ρυθμιστεί στον server, οπότε οι επιλογές email είναι ανενεργές.
          {DEV && <> Συμπλήρωσε τα <code>SMTP_*</code> στο <code>.env</code> του backend.</>}
        </div>
      )}

      <section className="card rise flex flex-col gap-5 p-6" style={{ "--i": 2 } as React.CSSProperties}>
        <Row title="Προγραμματισμένο briefing" hint="Στις ώρες που ορίζεις, το Nima συλλέγει άρθρα, φτιάχνει briefing και το στέλνει με email ή ειδοποίηση.">
          <Toggle checked={e.enabled} onChange={(v) => set({ enabled: v })} label="Προγραμματισμένο email" disabled={!canDeliver} />
        </Row>

        {user ? (
          // With accounts, mail goes only to the account's own verified address
          <Row title="Στο email μου" hint={user.email}>
            <Toggle checked={e.recipients.length > 0} onChange={(v) => set({ recipients: v ? [user.email] : [] })} label="Αποστολή στο email μου" />
          </Row>
        ) : (
        <div className="flex flex-col gap-2">
          <span className="tech-label">Παραλήπτες</span>
          <div className="flex flex-wrap gap-2">
            {e.recipients.map((r) => (
              <span key={r} className="fade-in inline-flex items-center gap-2 rounded-full border border-line-strong bg-chip py-1 pr-1.5 pl-3 text-sm">
                {r}
                <button aria-label={`Αφαίρεση ${r}`} className="flex size-5 items-center justify-center rounded-full text-ink-muted hover:bg-high-bg hover:text-high" onClick={() => set({ recipients: e.recipients.filter((x) => x !== r) })}>×</button>
              </span>
            ))}
            {e.recipients.length === 0 && <span className="text-sm text-ink-muted">Κανένας ακόμα.</span>}
          </div>
          <form className="flex flex-wrap gap-2" onSubmit={(ev) => { ev.preventDefault(); addRecipient(); }}>
            <input
              value={draft}
              onChange={(ev) => setDraft(ev.target.value)}
              placeholder="name@example.com"
              aria-label="Νέος παραλήπτης"
              className="h-10 min-w-[240px] flex-1 rounded-lg border border-line-strong bg-bg px-3 text-sm text-ink focus:border-accent"
            />
            <button className="btn-secondary h-10" disabled={!draft.trim()}>Προσθήκη</button>
          </form>
          {draftErr && <span className="text-sm text-high">{draftErr}</span>}
        </div>
        )}

        <div className="flex flex-col gap-2">
          <span className="tech-label">Ώρες αποστολής ({cfg.data?.timezone ?? "Europe/Athens"})</span>
          <div className="flex flex-wrap items-center gap-2">
            {e.times.map((t, i) => (
              <span key={i} className="inline-flex items-center gap-1 rounded-lg border border-line-strong bg-bg pr-1 pl-2">
                <input
                  type="time"
                  value={t}
                  aria-label={`Ώρα ${i + 1}`}
                  onChange={(ev) => ev.target.value && set({ times: e.times.map((x, j) => (j === i ? ev.target.value : x)) })}
                  className="h-9 bg-transparent font-mono text-sm text-ink"
                />
                <button aria-label="Αφαίρεση ώρας" className="flex size-6 items-center justify-center rounded text-ink-muted hover:text-high" onClick={() => set({ times: e.times.filter((_, j) => j !== i) })}>×</button>
              </span>
            ))}
            <button className="btn-secondary h-9 px-3 text-sm" disabled={e.times.length >= 12} onClick={() => set({ times: [...e.times, "18:00"] })}>+ Ώρα</button>
          </div>
          {cfg.data && !cfg.data.scheduler_enabled && (
            <span className="text-xs text-ink-muted">
              Η αυτόματη αποστολή δεν είναι ενεργή στον server.
              {DEV && <> Τρέξε το backend με <code>SCHEDULER_ENABLED=true</code> ή <code>python -m app.cli scheduler</code>.</>}
            </span>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <label className="flex flex-col gap-2">
            <span className="tech-label">Περίοδος briefing</span>
            <select value={e.hours} onChange={(ev) => set({ hours: Number(ev.target.value) })} className="h-10 rounded-lg border border-line-strong bg-bg px-3 text-sm text-ink">
              {[12, 24, 48, 72, 168].map((h) => <option key={h} value={h}>{h === 168 ? "Εβδομάδα" : `Τελευταίες ${h} ώρες`}</option>)}
            </select>
          </label>
          <Row title="Μόνο αν υπάρχει είδηση υψηλής σημασίας" hint="Αλλιώς δεν στέλνεται τίποτα εκείνη την ώρα.">
            <Toggle checked={e.only_if_high} onChange={(v) => set({ only_if_high: v })} label="Μόνο υψηλής σημασίας" />
          </Row>
        </div>

        <div className="flex flex-col gap-3">
          <Row
            title="Διαφορετικές θεματικές στο email"
            hint={custom ? "Ενεργό: διάλεξε παρακάτω ποιες θεματικές θα έχει το email." : "Ανενεργό: το email έχει τις θεματικές που ακολουθείς, όπως φαίνονται παρακάτω."}
          >
            <Toggle checked={custom} onChange={(v) => set({ topic_ids: v ? [...prefs.topic_ids] : null })} label="Διαφορετικές θεματικές στο email" />
          </Row>
          <div className="flex flex-wrap gap-2">
            {topics.data?.filter((t) => custom || emailTopics.has(t.id)).map((t) => {
              const on = emailTopics.has(t.id);
              return (
                <button
                  key={t.id}
                  type="button"
                  disabled={!custom}
                  aria-pressed={on}
                  onClick={() => set({ topic_ids: on ? [...emailTopics].filter((x) => x !== t.id) : [...emailTopics, t.id] })}
                  className={`inline-flex h-9 items-center gap-2 rounded-full border px-3 text-sm transition-all disabled:cursor-default ${on ? "border-accent/70 bg-accent/10 text-ink" : "border-line-strong text-ink-muted hover:border-accent/50"}`}
                >
                  <TopicIcon id={t.id} className="size-4" /> {t.name}
                </button>
              );
            })}
            {!custom && <Link to="/settings/topics" className="self-center text-sm">Αλλαγή θεματικών →</Link>}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 border-t border-line pt-4">
          <button className="btn-primary" onClick={runNow} disabled={run.busy || !canSendNow || save === "saving"}>
            {run.busy ? "Δημιουργία και αποστολή…" : "Αποστολή briefing τώρα"}
          </button>
          {!canSendNow && cfg.data && <span className="text-sm text-ink-muted">{sendNowHint}</span>}
          {run.msg && <span className={`fade-in text-sm ${run.ok ? "text-fact" : "text-ink-soft"}`}>{run.msg}</span>}
        </div>
      </section>

      <section className="card rise flex flex-col gap-4 p-6" style={{ "--i": 3 } as React.CSSProperties}>
        <Row title="Email για νέες εξελίξεις σε ειδήσεις που παρακολουθείς" hint="Στέλνεται όταν βρεθούν νέα άρθρα για ειδήσεις με «Παρακολούθηση».">
          <Toggle checked={!!smtpOk && e.follow_alerts} onChange={(v) => set({ follow_alerts: v })} label="Email για παρακολουθούμενες ειδήσεις" disabled={!smtpOk} />
        </Row>
        <Link to="/following" className="text-sm">Ειδήσεις που παρακολουθώ →</Link>
      </section>
    </Page>
  );
}

function Row({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div className="flex flex-col gap-0.5">
        <span className="text-[15px] font-semibold text-ink-strong">{title}</span>
        {hint && <span className="text-[13px] text-ink-muted">{hint}</span>}
      </div>
      {children}
    </div>
  );
}
