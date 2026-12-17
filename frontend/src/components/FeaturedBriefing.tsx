import { Link } from "react-router";
import { api } from "../api/client";
import type { BriefingSummary, Importance } from "../api/types";
import { fmtDateTime } from "../lib/format";
import { TopicIcon } from "../lib/icons";
import { eventPhotos, type Photo, usePhoto } from "../lib/photos";
import { eventAnchor, rankedEvents } from "../lib/rank";
import { useAsync } from "../lib/useAsync";
import Thumb from "./Thumb";

const IMP: Record<Importance, { label: string; dot: string }> = {
  high: { label: "Υψηλή", dot: "bg-high" },
  medium: { label: "Μέτρια", dot: "bg-estimate" },
  low: { label: "Χαμηλή", dot: "bg-ink-muted" },
};

/** Latest briefing: photo of its top story, stats, and its three most important stories. */
export default function FeaturedBriefing({ b, overlay }: { b: BriefingSummary; overlay?: React.ReactNode }) {
  const { data } = useAsync(() => api.briefing(b.id), [b.id]);
  const top = data ? rankedEvents(data).slice(0, 3) : null;
  const heroPhotos: Photo[] = top?.[0]
    ? eventPhotos(top[0].e)
    : b.cover?.image_url ? [{ image_url: b.cover.image_url }] : [];
  const href = `/briefings/${b.id}`;
  // Detail wins once loaded, so the hero always matches story #1 on the right
  const headline = top?.[0] ? { title: top[0].e.synthesis.title, topic: top[0].s.topic_name } : b.cover && { title: b.cover.title, topic: b.cover.topic_name };

  return (
    <section className="rise relative grid has-[[aria-expanded=true]]:z-20 gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]" aria-label="Τελευταίο briefing">
      <div className="relative">
      <Link to={href} className="group relative isolate flex h-full min-h-[340px] overflow-hidden rounded-2xl border border-line hover:no-underline max-sm:min-h-[300px]">
        <Backdrop photos={heroPhotos} topicId={top?.[0]?.s.topic_id ?? ""} />
        <div className="absolute inset-0 -z-10 bg-gradient-to-t from-[#031013] via-[#031013]/80 to-[#031013]/10" />
        <div className="flex w-full flex-col justify-end gap-3 p-7 text-[#f2fbfa] max-sm:p-5">
          <span className="flex w-fit items-center gap-2 rounded-full border border-white/25 bg-white/10 px-2.5 py-0.5 font-mono text-[11px] tracking-widest uppercase backdrop-blur">
            <span className="live-dot" /> Τελευταίο<span className="max-sm:hidden"> briefing</span> · {fmtDateTime(b.created_at)}
          </span>
          {headline && (
            <h2 className="m-0 line-clamp-3 max-w-2xl text-[28px] leading-tight font-bold max-sm:text-[22px]">{headline.title}</h2>
          )}
          <span className="text-[15px] text-[#cfe5e1]">{b.title}{headline && <> · {headline.topic}</>}</span>
          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <span className="flex gap-5 font-mono text-xs text-[#a9c9c4]">
              <Stat n={b.stats.events_count} label="γεγονότα" />
              <Stat n={b.stats.sources_count} label="πηγές" />
              <Stat n={b.stats.articles_count} label="άρθρα" />
            </span>
            <span className="btn-primary h-10 transition-transform group-hover:translate-x-0.5">Άνοιγμα →</span>
          </div>
        </div>
      </Link>
      {overlay}
      </div>

      <div className="card flex flex-col p-5 max-sm:p-4">
        <div className="tech-label mb-3">Κορυφαίες ειδήσεις</div>
        <ol className="m-0 flex list-none flex-col gap-1 p-0">
          {top
            ? top.map(({ e, s, si, ei }, i) => (
                <li key={eventAnchor(si, ei)} className="rise" style={{ "--i": i + 1 } as React.CSSProperties}>
                  <Link to={`${href}#${eventAnchor(si, ei)}`}
                    className="group -mx-2 flex items-center gap-3 rounded-xl p-2 transition-colors hover:bg-ink/5 hover:no-underline">
                    <Thumb photos={eventPhotos(e)} topicId={s.topic_id} className="h-16 w-24 max-sm:h-14 max-sm:w-20" />
                    <span className="flex min-w-0 flex-col gap-1">
                      <span className="line-clamp-2 text-[15px] leading-snug font-semibold text-ink-strong group-hover:text-accent">{e.synthesis.title}</span>
                      <span className="flex flex-wrap items-center gap-x-2 text-xs text-ink-muted">
                        <span className="inline-flex items-center gap-1"><TopicIcon id={s.topic_id} className="size-3.5" />{s.topic_name}</span>
                        <span aria-hidden>·</span>
                        <span className="inline-flex items-center gap-1">
                          <span className={`size-1.5 rounded-full ${IMP[e.synthesis.importance].dot}`} aria-hidden />
                          {IMP[e.synthesis.importance].label}
                        </span>
                        <span aria-hidden>·</span>
                        <span>{e.independent_sources} {e.independent_sources === 1 ? "πηγή" : "πηγές"}</span>
                      </span>
                    </span>
                  </Link>
                </li>
              ))
            : [0, 1, 2].map((i) => <li key={i} className="skeleton my-1 h-16 rounded-xl" />)}
        </ol>
        <Link to={href} className="mt-auto pt-3 text-sm font-medium">Όλες οι ειδήσεις του briefing →</Link>
      </div>
    </section>
  );
}

function Backdrop({ photos, topicId }: { photos: Photo[]; topicId: string }) {
  const { photo, onError } = usePhoto(photos);
  if (photo) {
    return (
      <img key={photo.image_url} src={photo.image_url} alt="" referrerPolicy="no-referrer" onError={onError}
        className="absolute inset-0 -z-10 h-full w-full object-cover transition-transform duration-[1.5s] ease-out group-hover:scale-105" />
    );
  }
  return (
    <div className="absolute inset-0 -z-10 flex items-center justify-end bg-gradient-to-br from-[#0f3b40] via-[#071d21] to-[#3a1a12] pr-10 text-accent/25" aria-hidden>
      <TopicIcon id={topicId} className="size-40" />
    </div>
  );
}

const Stat = ({ n, label }: { n: number; label: string }) => (
  <span><b className="text-base text-white">{n}</b> {label}</span>
);
