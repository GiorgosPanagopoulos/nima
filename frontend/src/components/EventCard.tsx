import { useState } from "react";
import type { BriefingEvent } from "../api/types";
import { fmtTime, latest } from "../lib/format";
import { Chip, ImportanceBadge, KindBadge } from "./Badges";
import SharePanel from "./SharePanel";

interface Props {
  event: BriefingEvent;
  defaultOpen: boolean;
  onRegenerateShare: () => Promise<void>;
}

export default function EventCard({ event, defaultOpen, onRegenerateShare }: Props) {
  const [open, setOpen] = useState(defaultOpen);
  const s = event.synthesis;
  // Citation numbers and URLs come only from stored sources; unknown ids are dropped.
  const byId = new Map(event.sources.map((r, i) => [r.article_id, { ref: r, n: i + 1 }]));
  const updated = event.sources.length ? fmtTime(latest(event.sources.map((r) => r.published_at))) : null;

  const badges = (
    <div className="flex flex-wrap gap-2">
      <ImportanceBadge importance={s.importance} />
      <Chip>
        Ανεξάρτητες πηγές: {event.independent_sources}
        {open && event.sources.length > event.independent_sources && ` από ${event.sources.length} άρθρα`}
      </Chip>
      {open && updated && <Chip>Τελ. ενημέρωση {updated}</Chip>}
    </div>
  );

  if (!open) {
    return (
      <article className="card flex flex-wrap items-center justify-between gap-4 px-6 py-5">
        {event.image?.image_url && <Thumb src={event.image.image_url} />}
        <div className="flex min-w-0 flex-[1_1_300px] flex-col gap-1.5">
          {badges}
          <h3 className="m-0 text-lg font-semibold text-ink-strong">{s.title}</h3>
          <p className="m-0 line-clamp-2 text-sm text-ink-muted">{s.summary}</p>
        </div>
        <button className="btn-secondary" onClick={() => setOpen(true)} aria-expanded={false}>Ανάπτυξη</button>
      </article>
    );
  }

  const cites = (ids: string[]) =>
    ids.flatMap((id) => {
      const c = byId.get(id);
      return c ? [<a key={id} href={c.ref.url} target="_blank" rel="noopener noreferrer" title={`${c.ref.source_name}: ${c.ref.title}`} className="ml-1">[{c.n}]</a>] : [];
    });

  return (
    <article className="card flex flex-col gap-3.5 p-6">
      <div className="flex flex-wrap items-start justify-between gap-2">
        {badges}
        {!defaultOpen && (
          <button className="text-sm text-ink-muted hover:text-ink" onClick={() => setOpen(false)} aria-expanded>
            Σύμπτυξη
          </button>
        )}
      </div>
      <h3 className="m-0 text-[22px] font-semibold text-ink-strong">{s.title}</h3>

      <div className="flex flex-wrap items-start gap-5">
        <p className="m-0 flex-[1_1_320px] text-[15px] leading-relaxed text-ink-soft">{s.summary}</p>
        {event.image?.image_url && (
          <figure className="m-0 flex flex-[0_1_360px] flex-col gap-1.5">
            <a href={event.image.url} target="_blank" rel="noopener noreferrer">
              <img
                src={event.image.image_url}
                alt=""
                loading="lazy"
                referrerPolicy="no-referrer"
                className="aspect-video w-full rounded-lg bg-chip object-cover"
                onError={(e) => e.currentTarget.closest("figure")?.remove()}
              />
            </a>
            <figcaption className="text-xs text-ink-muted">Φωτ.: {event.image.source_name}</figcaption>
          </figure>
        )}
      </div>

      {s.key_developments.length > 0 && (
        <div>
          <h4 className="mb-1.5 mt-0 text-[13px] font-bold text-ink-strong">Εξελίξεις</h4>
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

      <details open className="border-t border-line pt-3">
        <summary className="cursor-pointer text-[13px] font-bold text-ink-strong">Ανάλυση και εκτίμηση</summary>
        <p className="mb-0 mt-2 text-sm leading-relaxed text-ink-soft"><strong>Ανάλυση.</strong> {s.analysis}</p>
        <p className="mb-0 mt-2 text-sm italic leading-relaxed text-ink-soft">
          <strong className="not-italic">Εκτίμηση AI.</strong> {s.assessment}
        </p>
      </details>

      <div className="border-t border-line pt-3">
        <h4 className="mb-1.5 mt-0 text-[13px] font-bold text-ink-strong">Πηγές</h4>
        <ol className="m-0 flex list-none flex-col gap-1 p-0 text-sm">
          {event.sources.map((r, i) => (
            <li key={r.article_id}>
              [{i + 1}] <strong>{r.source_name}</strong> · {fmtTime(r.published_at)} ·{" "}
              <a href={r.url} target="_blank" rel="noopener noreferrer">{r.title}</a>
            </li>
          ))}
        </ol>
      </div>

      <SharePanel share={event.share} onRegenerate={onRegenerateShare} />
    </article>
  );
}

function Points({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return <div className="max-md:hidden" />;
  return (
    <div className="rounded-lg bg-inset px-3.5 py-3">
      <h4 className="mb-1 mt-0 text-[13px] font-bold text-ink-strong">{title}</h4>
      <ul className="m-0 flex list-disc flex-col gap-1 pl-4 text-sm leading-normal text-ink-soft">
        {items.map((x, i) => <li key={i}>{x}</li>)}
      </ul>
    </div>
  );
}

function Thumb({ src }: { src: string }) {
  return (
    <img
      src={src}
      alt=""
      loading="lazy"
      referrerPolicy="no-referrer"
      className="h-20 w-32 flex-[0_0_128px] rounded-lg bg-chip object-cover"
      onError={(e) => e.currentTarget.remove()}
    />
  );
}
