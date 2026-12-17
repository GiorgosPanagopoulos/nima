import { useState } from "react";
import { eventKey, type BriefingEvent } from "../api/types";
import { useFollows } from "../lib/follows";

export default function FollowButton({ briefingId, section, index, event }: {
  briefingId: string; section: number; index: number; event: BriefingEvent;
}) {
  const { follows, follow, unfollow } = useFollows();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();
  const key = eventKey(event.sources.map((r) => r.article_id));
  const current = follows?.find((f) => f.event_key === key);

  const toggle = async () => {
    setBusy(true);
    setErr(undefined);
    try {
      if (current) await unfollow(current.id); else await follow(briefingId, section, index);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <button
      type="button"
      onClick={toggle}
      disabled={busy}
      aria-pressed={!!current}
      title={err ?? (current ? "Σταμάτα να παρακολουθείς" : "Ειδοποίησέ με για νέες εξελίξεις")}
      className={`inline-flex h-9 items-center gap-1.5 rounded-lg border px-3 text-[13px] font-medium transition-all duration-300 disabled:opacity-60 ${
        err ? "border-high/60 text-high"
          : current ? "border-accent bg-accent/15 text-accent shadow-[0_0_16px_-4px_color-mix(in_oklab,var(--color-accent)_60%,transparent)]"
          : "border-line-strong bg-card text-ink-soft hover:-translate-y-0.5 hover:border-accent/60 hover:text-accent"
      }`}
    >
      <svg viewBox="0 0 24 24" className={`size-4 ${current ? "pop" : ""}`} key={String(!!current)} fill={current ? "currentColor" : "none"} stroke="currentColor" strokeWidth={1.8} strokeLinejoin="round" aria-hidden>
        <path d="M6 16V11a6 6 0 0112 0v5l2 2H4zM10 20a2 2 0 004 0" />
      </svg>
      {current ? "Παρακολουθείς" : "Παρακολούθηση"}
    </button>
  );
}
