import { useEffect, useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { BriefingSummary } from "../api/types";
import BriefingMenu from "../components/BriefingMenu";
import ConfirmDialog from "../components/ConfirmDialog";
import FeaturedBriefing from "../components/FeaturedBriefing";
import { ErrorBox, Loading } from "../components/Status";
import Thumb from "../components/Thumb";
import Welcome from "../components/Welcome";
import { Icon } from "../lib/icons";
import { useAsync } from "../lib/useAsync";
import Page, { Title } from "./Page";

type Pending = { ids: string[]; title: string } | null;

export default function BriefingsList() {
  const { data, error, loading, reload } = useAsync(() => api.briefings(), []);
  const [items, setItems] = useState<BriefingSummary[] | null>(null);
  const [selecting, setSelecting] = useState(false);
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());
  const [pending, setPending] = useState<Pending>(null);
  useEffect(() => setItems(data ?? null), [data]);

  const list = items ?? [];
  const [latest, ...older] = list;
  const toggle = (id: string) => setSelected((s) => {
    const n = new Set(s);
    if (!n.delete(id)) n.add(id);
    return n;
  });
  const stopSelecting = () => { setSelecting(false); setSelected(new Set()); };
  const askDelete = (b: BriefingSummary) => setPending({ ids: [b.id], title: b.title });

  const remove = async (ids: string[]) => {
    if (ids.length === 1) await api.deleteBriefing(ids[0]!);
    else await api.deleteBriefings(ids);
    setItems((xs) => xs?.filter((x) => !ids.includes(x.id)) ?? null);
    stopSelecting();
  };

  const check = (b: BriefingSummary, onPhoto = false) => selecting && (
    <label className={`absolute left-3 z-10 flex ${onPhoto ? "top-3" : "top-1/2 -translate-y-1/2"} size-11 cursor-pointer items-center justify-center rounded-full border ${
      onPhoto ? "border-white/30 bg-black/40 backdrop-blur" : "border-line-strong bg-card"}`}>
      <input type="checkbox" checked={selected.has(b.id)} onChange={() => toggle(b.id)} aria-label={`Επιλογή: ${b.title}`} />
    </label>
  );

  return (
    <Page>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tech-label">Οι ενημερώσεις σου</div>
          <Title>Briefings</Title>
        </div>
        <div className="flex gap-2">
          {list.length > 0 && (
            <button type="button" className="btn-secondary" aria-pressed={selecting} onClick={() => (selecting ? stopSelecting() : setSelecting(true))}>
              <Icon name="select" className="size-4" /> {selecting ? "Τέλος" : "Επιλογή"}
            </button>
          )}
          <Link to="/new" className="btn-primary hover:no-underline">+ Νέο briefing</Link>
        </div>
      </header>
      {loading && !data && <Loading rows={3} />}
      {error && <ErrorBox error={error} onRetry={reload} />}
      {/* Onboarding only until the first briefing exists */}
      {items && items.length === 0 && <Welcome />}
      {latest && (
        <FeaturedBriefing key={latest.id} b={latest} overlay={<>
          {check(latest, true)}
          {!selecting && <BriefingMenu id={latest.id} tone="photo" className="absolute top-3 right-3 z-10" onDelete={() => askDelete(latest)} />}
        </>} />
      )}
      {older.length > 0 && (
        <section className="flex flex-col gap-3" aria-labelledby="older-title">
          <h2 id="older-title" className="tech-label m-0 mt-2">Παλαιότερα</h2>
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {older.map((b, i) => (
              <li key={b.id} className="rise relative has-[[aria-expanded=true]]:z-20" style={{ "--i": i + 2 } as React.CSSProperties}>
                <OlderRow b={b} indent={selecting} />
                {check(b)}
                {!selecting && <BriefingMenu id={b.id} className="absolute top-1/2 right-2 -translate-y-1/2" onDelete={() => askDelete(b)} />}
              </li>
            ))}
          </ul>
        </section>
      )}

      {selecting && (
        <div className="fade-in sticky bottom-4 z-20 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line-strong bg-card/95 px-4 py-3 shadow-2xl backdrop-blur max-md:bottom-24">
          <span className="text-sm text-ink-soft">
            <b className="text-ink-strong">{selected.size}</b> επιλεγμένα
            <button type="button" className="ml-3 text-link hover:underline" onClick={() => setSelected(new Set(list.map((b) => b.id)))}>Όλα</button>
          </span>
          <button type="button" disabled={selected.size === 0}
            onClick={() => setPending({ ids: [...selected], title: `${selected.size} briefings` })}
            className="btn border border-high/50 bg-high-bg font-semibold text-high hover:brightness-110">
            <Icon name="trash" className="size-4" /> Διαγραφή
          </button>
        </div>
      )}

      <ConfirmDialog
        open={pending !== null}
        title={pending && pending.ids.length > 1 ? `Διαγραφή ${pending.ids.length} briefings;` : "Διαγραφή briefing;"}
        body={<>
          {pending?.ids.length === 1 && <><b className="text-ink-strong">{pending.title}</b><br /></>}
          Θα διαγραφεί οριστικά, μαζί με τις κοινοποιήσεις του. Οι ειδήσεις που παρακολουθείς μένουν. Αν το θέλεις, κάνε πρώτα εξαγωγή.
        </>}
        confirmLabel="Διαγραφή"
        onConfirm={() => remove(pending?.ids ?? [])}
        onClose={() => setPending(null)}
      />
    </Page>
  );
}

function OlderRow({ b, indent }: { b: BriefingSummary; indent: boolean }) {
  return (
    <Link to={`/briefings/${b.id}`}
      className={`card glow group flex items-center gap-4 p-3 hover:no-underline max-sm:gap-3 ${indent ? "pl-16 pr-4" : "pr-16"}`}>
      <Thumb photos={b.cover?.image_url ? [{ image_url: b.cover.image_url }] : []} className="h-16 w-24 max-sm:h-14 max-sm:w-20" />
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="font-semibold text-ink-strong">{b.title}</span>
        {b.cover && <span className="truncate text-sm text-ink-soft">{b.cover.title}</span>}
        <span className="font-mono text-[11px] text-ink-muted">
          <span className="max-sm:hidden">{b.type === "scheduled" ? "Προγραμματισμένο" : "Χειροκίνητο"} · </span>{b.stats.events_count} γεγονότα · {b.stats.sources_count} πηγές
        </span>
      </span>
    </Link>
  );
}
