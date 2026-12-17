import { useState } from "react";
import type { BriefingEvent } from "../api/types";

// Link always points to the earliest cited source (from the DB, never the LLM).
export function primaryUrl(ev: BriefingEvent): string | null {
  const cited = new Set(ev.synthesis.source_article_ids);
  const refs = ev.sources.filter((r) => cited.has(r.article_id));
  const pool = refs.length ? refs : ev.sources;
  if (!pool.length) return null;
  return pool.reduce((a, b) => (new Date(b.published_at) < new Date(a.published_at) ? b : a)).url;
}

const enc = encodeURIComponent;

function links(ev: BriefingEvent, url: string) {
  const s = ev.synthesis;
  const xText = ev.share?.posts.x ?? s.title;
  const body = `${s.title}\n\n${s.summary}\n\nΠρωτότυπο άρθρο: ${url}\n\nΑπό το Nima`;
  return {
    x: `https://x.com/intent/tweet?text=${enc(xText)}&url=${enc(url)}`,
    linkedin: ev.share?.intents.linkedin ?? `https://www.linkedin.com/sharing/share-offsite/?url=${enc(url)}`,
    facebook: ev.share?.intents.facebook ?? `https://www.facebook.com/sharer/sharer.php?u=${enc(url)}`,
    mail: `mailto:?subject=${enc(s.title)}&body=${enc(body)}`,
  };
}

const ICONS = {
  x: "M4 4l16 16M20 4L4 20",
  linkedin: "M5 9v10M5 5v.01M9 19v-6a3 3 0 016 0v6M9 9v10",
  facebook: "M14 8h3V4h-3a4 4 0 00-4 4v3H7v4h3v6h4v-6h3l1-4h-4V8z",
  mail: "M3 6h18v12H3zM3 7l9 6 9-6",
  link: "M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1",
  share: "M12 3v12M7 8l5-5 5 5M5 13v7h14v-7",
  check: "M5 12l5 5 9-10",
} as const;

function Glyph({ d }: { d: string }) {
  return (
    <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth={1.9} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={d} />
    </svg>
  );
}

const btn =
  "inline-flex size-9 items-center justify-center rounded-lg border border-line-strong bg-card text-ink-soft transition-all hover:-translate-y-0.5 hover:border-accent/60 hover:text-accent hover:no-underline";

/** Quick share for one news item: X, LinkedIn, Facebook, email, native share sheet, copy link. */
export default function ShareBar({ event }: { event: BriefingEvent }) {
  const [copied, setCopied] = useState(false);
  const url = primaryUrl(event);
  if (!url) return null;
  const l = links(event, url);
  const canNative = typeof navigator !== "undefined" && "share" in navigator;

  const copy = async () => {
    await navigator.clipboard.writeText(url);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };
  const native = () =>
    navigator.share({ title: event.synthesis.title, text: event.synthesis.summary, url }).catch(() => undefined);

  const ext = { target: "_blank", rel: "noopener noreferrer" } as const;
  return (
    <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Κοινοποίηση είδησης">
      {canNative && (
        <button type="button" className={btn} onClick={native} title="Κοινοποίηση"><Glyph d={ICONS.share} /></button>
      )}
      <a className={btn} href={l.x} {...ext} title="Κοινοποίηση στο X" aria-label="X"><Glyph d={ICONS.x} /></a>
      <a className={btn} href={l.linkedin} {...ext} title="Κοινοποίηση στο LinkedIn" aria-label="LinkedIn"><Glyph d={ICONS.linkedin} /></a>
      <a className={btn} href={l.facebook} {...ext} title="Κοινοποίηση στο Facebook" aria-label="Facebook"><Glyph d={ICONS.facebook} /></a>
      <a className={btn} href={l.mail} title="Αποστολή με email" aria-label="Email"><Glyph d={ICONS.mail} /></a>
      <button type="button" className={btn} onClick={copy} title="Αντιγραφή link" aria-label="Αντιγραφή link">
        <span key={String(copied)} className={copied ? "pop text-fact" : ""}><Glyph d={copied ? ICONS.check : ICONS.link} /></span>
      </button>
    </div>
  );
}
