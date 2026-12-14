import { useState } from "react";
import type { BriefingEvent } from "../api/types";
import { fmtTime, latest } from "../lib/format";
import { Chip, ImportanceBadge, KindBadge } from "./Badges";
import EventImage from "./EventImage";
import FollowButton from "./FollowButton";
import ShareBar from "./ShareBar";
import SharePanel from "./SharePanel";

interface Props {
  briefingId: string;
  section: number;
  event: BriefingEvent;
  topicId: string;
  defaultOpen: boolean;
  index: number;
  onRegenerateShare: () => Promise<void>;
}

export default function EventCard({ briefingId, section, event, topicId, defaultOpen, index, onRegenerateShare }: Props) {
  const [open, setOpen] = useState(defaultOpen);
  const s = event.synthesis;
  // Citation numbers and URLs come only from stored sources; unknown ids are dropped.
  const byId = new Map(event.sources.map((r, i) => [r.article_id, { ref: r, n: i + 1 }]));
  const updated = event.sources.length ? fmtTime(latest(event.sources.map((r) => r.published_at))) : null;
  const accent = s.importance === "high" ? "before:bg-high" : s.importance === "medium" ? "before:bg-estimate" : "before:bg-line-strong";

  const cites = (ids: string[]) =>
    ids.flatMap((id) => {
      const c = byId.get(id);
      return c
        ? [<a key={id} href={c.ref.url} target="_blank" rel="noopener noreferrer" title={`${c.ref.source_name}: ${c.ref.title}`} className="ml-1 font-mono text-[13px]">[{c.n}]</a>]
        : [];
    });

  return (
    <article
      className={`card glow rise relative flex flex-col gap-4 overflow-hidden p-6 before:absolute before:top-0 before:bottom-0 before:left-0 before:w-[3px] ${accent} max-sm:p-4`}
      style={{ "--i": index } as React.CSSProperties}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <ImportanceBadge importance={s.importance} />
          <Chip>
            Ανεξάρτητες πηγές: {event.independent_sources}
            {event.sources.length > event.independent_sources && ` από ${event.sources.length} άρθρα`}
          </Chip>
          {updated && <Chip><span className="font-mono">{updated}</span></Chip>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <FollowButton briefingId={briefingId} section={section} index={index} event={event} />
          <ShareBar event={event} />
        </div>
      </div>

      <div className="flex flex-wrap items-start gap-5">
        <div className={`transition-[flex-basis] duration-500 max-sm:basis-full ${open ? "basis-[360px]" : "basis-36"} shrink-0 grow-0`}>
          <EventImage src={event.image?.image_url} href={event.image?.url} credit={event.image?.source_name} topicId={topicId} size={open ? "hero" : "thumb"} />
        </div>
        <div className="flex min-w-0 flex-[1_1_300px] flex-col gap-2">
          <h3 className={`m-0 font-semibold text-ink-strong transition-[font-size] duration-300 ${open ? "text-[22px]" : "text-lg"}`}>{s.title}</h3>
          <p className={`m-0 leading-relaxed text-ink-soft ${open ? "text-[15px]" : "line-clamp-2 text-sm"}`}>{s.summary}</p>
          <button
            className="mt-1 inline-flex w-fit items-center gap-1.5 font-mono text-xs tracking-wider text-gold uppercase hover:text-[#e3bd45]"
            onClick={() => setOpen((o) => !o)}
            aria-expanded={open}
          >
            {open ? "Σύμπτυξη" : "Εξελίξεις, ανάλυση, πηγές"}
            <svg viewBox="0 0 24 24" className={`size-3.5 transition-transform duration-300 ${open ? "rotate-180" : ""}`} fill="none" stroke="currentColor" strokeWidth={2.2} aria-hidden><path d="M6 9l6 6 6-6" /></svg>
          </button>
        </div>
      </div>

      <div className="nima-collapse" data-open={open} inert={!open}>
        <div>
          <div className="flex flex-col gap-4 pt-1">
            {s.key_developments.length > 0 && (
              <div>
                <h4 className="tech-label mb-2 mt-0">Εξελίξεις</h4>
                <ul className="m-0 flex list-none flex-col gap-2 p-0 text-[15px] leading-normal">
                  {s.key_developments.map((d, i) => (
                    <li key={i}><KindBadge kind={d.kind} />{d.text}{cites(d.article_ids)}</li>
                  ))}
                </ul>
              </div>
            )}

            {(s.common_points.length > 0 || s.differences_between_sources.length > 0) && (
              <div className="grid gap-4 md:grid-cols-2">
                <Points title="Κοινά σημεία" items={s.common_points} />
                <Points title="Διαφορές μεταξύ πηγών" items={s.differences_between_sources} />
              </div>
            )}

            <div className="border-t border-line pt-3">
              <h4 className="tech-label mb-2 mt-0">Ανάλυση και εκτίμηση</h4>
              <p className="m-0 text-sm leading-relaxed text-ink-soft"><strong>Ανάλυση.</strong> {s.analysis}</p>
              <p className="mb-0 mt-2 text-sm italic leading-relaxed text-ink-soft">
                <strong className="not-italic">Εκτίμηση AI.</strong> {s.assessment}
              </p>
            </div>

            <div className="border-t border-line pt-3">
              <h4 className="tech-label mb-2 mt-0">Πηγές</h4>
              <ol className="m-0 flex list-none flex-col gap-2 p-0 text-sm">
                {event.sources.map((r, i) => (
                  <li key={r.article_id} className="flex items-center gap-3">
                    {r.image_url ? (
                      <img src={r.image_url} alt="" loading="lazy" referrerPolicy="no-referrer" className="h-9 w-14 shrink-0 rounded object-cover" onError={(e) => (e.currentTarget.style.visibility = "hidden")} />
                    ) : (
                      <span className="h-9 w-14 shrink-0 rounded bg-chip" aria-hidden />
                    )}
                    <span className="min-w-0">
                      <span className="font-mono text-ink-muted">[{i + 1}]</span> <strong>{r.source_name}</strong>{" "}
                      <span className="font-mono text-xs text-ink-muted">{fmtTime(r.published_at)}</span> ·{" "}
                      <a href={r.url} target="_blank" rel="noopener noreferrer">{r.title}</a>
                    </span>
                  </li>
                ))}
              </ol>
            </div>

            <SharePanel share={event.share} onRegenerate={onRegenerateShare} />
          </div>
        </div>
      </div>
    </article>
  );
}

function Points({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return <div className="max-md:hidden" />;
  return (
    <div className="rounded-lg border border-line bg-inset/70 px-3.5 py-3">
      <h4 className="tech-label mb-1.5 mt-0">{title}</h4>
      <ul className="m-0 flex list-disc flex-col gap-1 pl-4 text-sm leading-normal text-ink-soft">
        {items.map((x, i) => <li key={i}>{x}</li>)}
      </ul>
    </div>
  );
}
