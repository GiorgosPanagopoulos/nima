import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { api } from "../api/client";
import type { Answer, Citation, SearchHit } from "../api/types";
import AiNotice from "../components/AiNotice";
import { Chip, KindBadge } from "../components/Badges";
import { Empty, ErrorBox } from "../components/Status";
import { fmtDateTime, hostOf } from "../lib/format";
import Page, { Title } from "./Page";

const PERIODS = [
  { h: 24, label: "24 ώρες" },
  { h: 72, label: "3 ημέρες" },
  { h: 168, label: "Εβδομάδα" },
  { h: 720, label: "Μήνας" },
];
const EXAMPLES = [
  "Τι έγινε με τα ελληνοτουρκικά αυτή την εβδομάδα;",
  "Ποιες είναι οι εξελίξεις στην ενέργεια στην Ανατολική Μεσόγειο;",
  "Τι ανακοινώθηκε για τους εξοπλισμούς;",
];
const LS_HISTORY = "nima.ask.history";

const loadHistory = (): string[] => {
  try { return JSON.parse(localStorage.getItem(LS_HISTORY) ?? "[]"); } catch { return []; }
};

interface State {
  answer?: Answer;
  hits?: SearchHit[];
  answerError?: Error;
  searchError?: Error;
  asking: boolean;
  searching: boolean;
}
const IDLE: State = { asking: false, searching: false };

export default function Ask() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const hours = Number(params.get("h")) || 168;
  const [draft, setDraft] = useState(q);
  const [st, setSt] = useState<State>(IDLE);
  const [history, setHistory] = useState(loadHistory);
  const [tick, setTick] = useState(0);
  const abort = useRef<AbortController>(null);

  // The URL is the source of truth, so a question can be bookmarked or reloaded.
  useEffect(() => {
    setDraft(q);
    if (!q) { setSt(IDLE); return; }
    abort.current?.abort();
    const ctl = (abort.current = new AbortController());
    setSt({ asking: true, searching: true });
    const live = () => !ctl.signal.aborted;
    api.search(q, hours, ctl.signal)
      .then((hits) => live() && setSt((s) => ({ ...s, hits, searching: false })))
      .catch((e: Error) => live() && setSt((s) => ({ ...s, searchError: e, searching: false })));
    api.ask(q, hours, ctl.signal)
      .then((answer) => live() && setSt((s) => ({ ...s, answer, asking: false })))
      .catch((e: Error) => live() && setSt((s) => ({ ...s, answerError: e, asking: false })));
    return () => ctl.abort();
  }, [q, hours, tick]);

  const run = (question: string, h = hours) => {
    const t = question.trim();
    if (t.length < 3) return;
    const next = [t, ...history.filter((x) => x !== t)].slice(0, 8);
    setHistory(next);
    localStorage.setItem(LS_HISTORY, JSON.stringify(next));
    setParams({ q: t, h: String(h) });
  };

  const busy = st.asking || st.searching;

  return (
    <Page wide>
      <Title>Ερώτηση στις ειδήσεις</Title>

      <form
        className="card flex flex-col gap-4 p-5"
        onSubmit={(e) => { e.preventDefault(); run(draft); }}
      >
        <label htmlFor="ask-q" className="text-sm font-bold text-ink-strong">
          Ρώτα κάτι ή γράψε λέξεις για αναζήτηση
        </label>
        <div className="flex flex-wrap gap-3">
          <input
            id="ask-q"
            type="search"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="π.χ. Τι έγινε με τα ελληνοτουρκικά αυτή την εβδομάδα;"
            maxLength={500}
            autoFocus
            className="h-12 min-w-0 flex-[1_1_360px] rounded-lg border border-line-strong bg-inset px-4 text-[15px] text-ink placeholder:text-ink-muted focus:border-accent focus:outline-none"
          />
          <button type="submit" className="btn-primary h-12 px-6" disabled={draft.trim().length < 3 || busy}>
            {busy ? "Αναζήτηση…" : "Ρώτα"}
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm" role="radiogroup" aria-label="Περίοδος">
          <span className="text-ink-muted">Περίοδος:</span>
          {PERIODS.map((p) => (
            <button
              key={p.h}
              type="button"
              role="radio"
              aria-checked={hours === p.h}
              onClick={() => (q ? run(q, p.h) : setParams({ h: String(p.h) }))}
              className={`h-9 rounded-lg px-3 ${hours === p.h ? "border-2 border-accent text-ink-strong" : "border border-line-strong text-ink-soft hover:border-ink-muted"}`}
            >
              {p.label}
            </button>
          ))}
        </div>
      </form>

      {!q && <Suggestions items={history.length ? history : EXAMPLES} recent={history.length > 0} onPick={run} />}

      {q && (
        <div className="flex flex-wrap items-start gap-6">
          <div className="flex min-w-0 flex-[3_1_520px] flex-col gap-4">
            {st.asking && <Thinking />}
            {st.answerError && <ErrorBox error={st.answerError} onRetry={() => setTick((t) => t + 1)} />}
            {st.answer && <AnswerCard a={st.answer} />}
          </div>
          <aside className="flex min-w-0 flex-[2_1_320px] flex-col gap-3">
            <h2 className="m-0 text-base font-semibold text-ink-strong">Σχετικά δημοσιεύματα</h2>
            {st.searching && <div className="text-sm text-ink-muted">Αναζήτηση…</div>}
            {st.searchError && <ErrorBox error={st.searchError} />}
            {st.hits && <Hits hits={st.hits} />}
          </aside>
        </div>
      )}
    </Page>
  );
}

function Suggestions({ items, recent, onPick }: { items: string[]; recent: boolean; onPick: (q: string) => void }) {
  return (
    <section className="flex flex-col gap-2.5">
      <h2 className="m-0 text-sm font-semibold text-ink-muted">{recent ? "Πρόσφατες ερωτήσεις" : "Παραδείγματα"}</h2>
      <div className="flex flex-wrap gap-2">
        {items.map((x) => (
          <button key={x} className="btn-secondary h-auto min-h-10 py-2 text-left text-sm" onClick={() => onPick(x)}>{x}</button>
        ))}
      </div>
    </section>
  );
}

function Thinking() {
  return (
    <div role="status" className="card flex items-center gap-3 p-6 text-sm text-ink-soft">
      <span className="size-5 animate-spin rounded-full border-2 border-line-strong border-t-accent" aria-hidden />
      Διαβάζω τα σχετικά άρθρα και συνθέτω απάντηση…
    </div>
  );
}

function AnswerCard({ a }: { a: Answer }) {
  const byN = new Map(a.citations.map((c) => [c.n, c]));
  if (!a.answerable) {
    return (
      <Empty>
        <div className="font-semibold text-ink-soft">Δεν βρέθηκε απάντηση στα δημοσιεύματα της περιόδου.</div>
        {a.gaps && <p className="mb-0 mt-2 text-sm">{a.gaps}</p>}
      </Empty>
    );
  }
  return (
    <article className="card flex flex-col gap-4 p-6">
      <div className="flex flex-wrap gap-2">
        <Chip>Ανεξάρτητες πηγές: {a.independent_sources}{a.citations.length > a.independent_sources && ` από ${a.citations.length} άρθρα`}</Chip>
        <Chip>{a.retrieved} άρθρα εξετάστηκαν</Chip>
      </div>
      <ul className="m-0 flex list-none flex-col gap-3 p-0">
        {a.claims.map((c, i) => (
          <li key={i} className="text-[15px] leading-relaxed text-ink">
            <KindBadge kind={c.kind} />
            {c.text}
            {c.citations.map((n) => {
              const ref = byN.get(n);
              return ref ? (
                <a key={n} href={ref.url} target="_blank" rel="noopener noreferrer" title={`${ref.source_name}: ${ref.title}`} className="ml-1 text-sm">
                  [{n}]
                </a>
              ) : null;
            })}
          </li>
        ))}
      </ul>
      {a.gaps && (
        <p className="m-0 rounded-lg border border-line bg-inset px-4 py-3 text-sm text-ink-soft">
          <span className="font-semibold text-estimate">Κενά / διαφωνίες: </span>{a.gaps}
        </p>
      )}
      <Sources items={a.citations} />
      <AiNotice model={a.llm_model} />
      <p className="m-0 text-xs text-ink-muted">Τα links προέρχονται από τη βάση, όχι από το μοντέλο.</p>
    </article>
  );
}

function Sources({ items }: { items: Citation[] }) {
  return (
    <section className="border-t border-line pt-3">
      <h3 className="m-0 mb-2 text-sm font-semibold text-ink-strong">Πηγές</h3>
      <ol className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
        {items.map((c) => (
          <li key={c.n} className="flex gap-2">
            <span className="w-7 shrink-0 text-ink-muted">[{c.n}]</span>
            <span className="min-w-0">
              <a href={c.url} target="_blank" rel="noopener noreferrer">{c.title}</a>
              <span className="text-ink-muted"> · {c.source_name} · {fmtDateTime(c.published_at)}</span>
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}

// Reposts of the same text collapse into one entry.
function Hits({ hits }: { hits: SearchHit[] }) {
  if (!hits.length) return <div className="text-sm text-ink-muted">Κανένα σχετικό δημοσίευμα.</div>;
  const groups = new Map<number, [SearchHit, ...SearchHit[]]>();
  for (const h of hits) {
    const g = groups.get(h.origin_group);
    if (g) g.push(h); else groups.set(h.origin_group, [h]);
  }
  return (
    <ul className="m-0 flex list-none flex-col gap-2.5 p-0">
      {[...groups.values()].map(([h, ...dups]) => (
        <li key={h.article_id} className="card flex flex-col gap-1 p-4">
          <a href={h.url} target="_blank" rel="noopener noreferrer" className="font-medium">{h.title}</a>
          <span className="text-xs text-ink-muted">
            {h.source_name} · {fmtDateTime(h.published_at)}
            {dups.length > 0 && (
              <span title={dups.map((d) => hostOf(d.url)).join(", ")}> · +{dups.length} αναδημοσίευση{dups.length > 1 ? "εις" : ""}</span>
            )}
          </span>
          {h.snippet && <p className="m-0 line-clamp-2 text-[13px] text-ink-soft">{h.snippet}</p>}
        </li>
      ))}
    </ul>
  );
}
