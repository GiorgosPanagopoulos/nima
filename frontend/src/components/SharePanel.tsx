import { useId, useState } from "react";
import type { Platform, SharePack } from "../api/types";
import { hostOf } from "../lib/format";
import AiNotice from "./AiNotice";

// t.co counts each link as 23 chars + 1 space; matches social.py fit_x
const X_ROOM = 280 - 23 - 1;

const PLATFORMS: { key: Platform; label: string; action: string; cls: string }[] = [
  { key: "linkedin", label: "LinkedIn", action: "Αντιγραφή και LinkedIn", cls: "bg-[#0a66c2] hover:bg-[#0b74dc]" },
  { key: "facebook", label: "Facebook", action: "Αντιγραφή και Facebook", cls: "bg-[#1877f2] hover:bg-[#3186f5]" },
  { key: "x", label: "X", action: "Άνοιγμα στο X", cls: "border border-line-strong bg-black hover:bg-[#111]" },
];

interface Props {
  share: SharePack | null;
  onRegenerate: () => Promise<void>;
}

export default function SharePanel({ share, onRegenerate }: Props) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();

  const regen = async () => {
    setBusy(true);
    setErr(undefined);
    try { await onRegenerate(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };

  return (
    <section className="flex flex-col gap-3 rounded-[10px] border border-line bg-inset p-4" aria-label="Κοινοποίηση">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="m-0 text-sm font-bold text-ink-strong">Κοινοποίηση</h4>
        <div className="flex flex-wrap items-center gap-3 text-xs text-ink-muted">
          {share && <span>Link στο post: {hostOf(share.url)} (πρώτη πηγή)</span>}
          <button className="text-link hover:text-link-hover disabled:opacity-50" onClick={regen} disabled={busy}>
            {busy ? "Δημιουργία…" : share ? "Νέα posts" : "Δημιουργία posts"}
          </button>
        </div>
      </div>
      {share && <AiNotice compact />}
      {err && <div role="alert" className="text-xs text-high">{err}</div>}
      {share && (
        // key resets edited text when posts are regenerated
        <div key={share.posts.x} className="grid gap-3 md:grid-cols-3">
          {PLATFORMS.map((p) => <PostBox key={p.key} platform={p} share={share} />)}
        </div>
      )}
    </section>
  );
}

function PostBox({ platform: p, share }: { platform: (typeof PLATFORMS)[number]; share: SharePack }) {
  const [text, setText] = useState(share.posts[p.key]);
  const [copied, setCopied] = useState(false);
  const id = useId();
  const over = p.key === "x" && text.length > X_ROOM;

  const open = async () => {
    if (p.key === "x") {
      const url = new URL("https://x.com/intent/tweet");
      url.searchParams.set("text", text);
      url.searchParams.set("url", share.url);
      window.open(url, "_blank", "noopener");
      return;
    }
    // LinkedIn/Facebook ignore prefilled text: copy, then user pastes
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } finally {
      window.open(share.intents[p.key], "_blank", "noopener");
    }
  };

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[13px] font-semibold">
        {p.label}
        {p.key === "x" && (
          <span className={`font-normal ${over ? "text-high" : "text-ink-muted"}`}> · {text.length}/{X_ROOM}</span>
        )}
      </label>
      <textarea
        id={id}
        rows={6}
        value={text}
        onChange={(e) => setText(e.target.value)}
        className="resize-y rounded-lg border border-line-strong bg-bg p-2 text-[13px] leading-[1.45] text-ink"
      />
      <button className={`btn text-sm font-semibold text-white ${p.cls}`} onClick={open} disabled={over}>
        {copied ? "Αντιγράφηκε" : p.action}
      </button>
    </div>
  );
}
