import { api } from "../api/client";
import { ErrorBox, Loading, SaveBadge } from "../components/Status";
import { TopicIcon } from "../lib/icons";
import { useAsync } from "../lib/useAsync";
import { usePrefs } from "../lib/usePrefs";
import Page, { Title } from "./Page";

export default function Topics() {
  const topics = useAsync(() => api.topics(), []);
  const { prefs, error, save, update } = usePrefs();
  const followed = new Set(prefs?.topic_ids ?? []);

  const toggle = (id: string) =>
    update((p) => ({
      ...p,
      topic_ids: p.topic_ids.includes(id) ? p.topic_ids.filter((x) => x !== id) : [...p.topic_ids, id],
    }));

  return (
    <Page>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tech-label">Τι θέλεις να ψάχνει το Nima</div>
          <Title>Θεματικές</Title>
        </div>
        <div className="flex items-center gap-3">
          <SaveBadge state={save} />
          <span className="font-mono text-sm text-ink-soft">{followed.size} επιλεγμένες</span>
        </div>
      </header>
      {(topics.loading || !prefs) && !error && !topics.error && <Loading rows={3} />}
      {topics.error && <ErrorBox error={topics.error} onRetry={topics.reload} />}
      {error && <ErrorBox error={error} />}
      {prefs && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {topics.data?.map((t, i) => {
            const on = followed.has(t.id);
            return (
              <button
                key={t.id}
                type="button"
                aria-pressed={on}
                onClick={() => toggle(t.id)}
                style={{ "--i": i } as React.CSSProperties}
                className={`rise group relative flex flex-col gap-2 overflow-hidden rounded-xl border p-5 text-left transition-all duration-300 hover:-translate-y-1 ${
                  on ? "border-accent/70 bg-accent/[.07] shadow-[0_8px_30px_-12px_color-mix(in_oklab,var(--color-accent)_50%,transparent)]" : "border-line bg-card hover:border-line-strong"
                }`}
              >
                <span className="flex items-center justify-between">
                  <span className={`flex size-10 items-center justify-center rounded-lg border transition-colors ${on ? "border-accent bg-accent text-bg" : "border-line-strong bg-chip text-ink-soft group-hover:text-accent"}`}>
                    <TopicIcon id={t.id} className="size-5" />
                  </span>
                  <span className={`flex size-6 items-center justify-center rounded-full border transition-all ${on ? "border-accent bg-accent text-bg" : "border-line-strong"}`}>
                    {on && <svg viewBox="0 0 24 24" className="pop size-3.5" fill="none" stroke="currentColor" strokeWidth={3} aria-hidden><path d="M5 12l5 5 9-10" /></svg>}
                  </span>
                </span>
                <span className="text-base font-semibold text-ink-strong">{t.name}</span>
                <span className="text-[13px] leading-relaxed text-ink-muted">{t.description}</span>
              </button>
            );
          })}
        </div>
      )}
      <p className="m-0 text-[13px] text-ink-muted">
        Οι επιλογές σου είναι η προεπιλογή στο «Νέο briefing» και στα emails. Το «Γενικά» φέρνει τις σημαντικότερες
        ειδήσεις από όλες τις πηγές. Νέες θεματικές προστίθενται στο <code>topics.yaml</code>.
      </p>
    </Page>
  );
}
