import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import { useAuth } from "../lib/auth";
import { useConfig } from "../lib/config";
import { Icon } from "../lib/icons";

/** "Αποστολή με email" with an inline popover; defaults to the recipients saved in Ειδοποιήσεις. */
export default function EmailButton({ briefingId }: { briefingId: string }) {
  const [open, setOpen] = useState(false);
  const [to, setTo] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [msg, setMsg] = useState("");
  const ref = useRef<HTMLDivElement>(null);
  const { user } = useAuth();
  const cfg = useConfig();
  const ready = !!cfg.data?.email_configured;

  useEffect(() => {
    if (!open) return;
    api.preferences().then((p) => setTo((t) => t || p.email.recipients.join(", "))).catch(() => undefined);
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    setState("sending");
    try {
      const list = user ? null : to.split(/[,;\s]+/).filter(Boolean);
      const r = await api.emailBriefing(briefingId, list);
      setState("sent");
      setMsg(`Στάλθηκε σε ${r.recipients} παραλήπτη${r.recipients === 1 ? "" : "ς"}.`);
    } catch (err) {
      setState("error");
      setMsg((err as Error).message);
    }
  };

  return (
    <div ref={ref} className="relative">
      <button
        className="btn-secondary"
        onClick={() => { setOpen((o) => !o); setState("idle"); }}
        aria-expanded={open}
        disabled={!ready}
        title={ready ? undefined : cfg.data ? "Η αποστολή email δεν έχει ρυθμιστεί" : undefined}
      >
        <Icon name="mail" className="size-4" /> Email
      </button>
      {open && (
        <form onSubmit={send} className="rise absolute right-0 z-20 mt-2 flex w-[340px] flex-col gap-3 rounded-xl border border-line-strong bg-card p-4 shadow-2xl shadow-black/50 max-sm:right-auto max-sm:left-0">
          <label className="tech-label" htmlFor="email-to">Παραλήπτες</label>
          {user ? (
            <span id="email-to" className="text-sm text-ink-soft">{user.email}</span>
          ) : (
            <input
              id="email-to"
              autoFocus
              value={to}
              onChange={(e) => setTo(e.target.value)}
              placeholder="name@example.com, ..."
              className="h-10 rounded-lg border border-line-strong bg-bg px-3 text-sm text-ink focus:border-accent"
            />
          )}
          <button className="btn-primary h-10" disabled={state === "sending" || (!user && !to.trim())}>
            {state === "sending" ? "Αποστολή…" : "Αποστολή briefing"}
          </button>
          {state === "sent" && <p className="fade-in m-0 text-sm text-fact">{msg}</p>}
          {state === "error" && <p className="fade-in m-0 text-sm text-high">{msg}</p>}
          <Link to="/settings/notifications" className="text-xs">Προγραμματισμένα emails →</Link>
        </form>
      )}
    </div>
  );
}
