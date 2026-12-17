import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import { Icon } from "../lib/icons";

/** "⋯" menu of a briefing: export (PDF via print, Markdown, JSON) and delete. */
export default function BriefingMenu({ id, onDelete, className = "", tone = "card" }: {
  id: string; onDelete: () => void; className?: string; tone?: "card" | "photo";
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const out = (e: PointerEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", out);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", out); document.removeEventListener("keydown", esc); };
  }, [open]);

  const base = "flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm hover:bg-ink/5 hover:no-underline";
  const item = `${base} text-ink hover:text-ink`;
  const btn = tone === "photo"
    ? "border-white/25 bg-black/35 text-white backdrop-blur hover:bg-black/55"
    : "border-transparent text-ink-muted hover:bg-ink/5 hover:text-ink";

  return (
    <div ref={ref} className={className || "relative"}>
      <button type="button" aria-label="Ενέργειες briefing" aria-haspopup="menu" aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className={`flex size-11 items-center justify-center rounded-full border transition-colors ${btn}`}>
        <Icon name="more" className="size-6" />
      </button>
      {open && (
        <div role="menu" className="pop absolute right-0 z-30 mt-1 w-56 rounded-xl border border-line bg-card p-1.5 shadow-2xl">
          <div className="px-3 pt-1.5 pb-1 text-xs font-medium text-ink-muted">Εξαγωγή</div>
          <a role="menuitem" className={item} href={api.printUrl(id)} target="_blank" rel="noopener" onClick={() => setOpen(false)}>
            <Icon name="print" className="size-4 text-ink-muted" /> PDF (εκτύπωση)
          </a>
          <a role="menuitem" className={item} href={api.exportUrl(id, "md")} download onClick={() => setOpen(false)}>
            <Icon name="download" className="size-4 text-ink-muted" /> Markdown
          </a>
          <a role="menuitem" className={item} href={api.exportUrl(id, "json")} download onClick={() => setOpen(false)}>
            <Icon name="download" className="size-4 text-ink-muted" /> JSON
          </a>
          <div className="my-1 border-t border-line" />
          <button role="menuitem" type="button" className={`${base} text-high`} onClick={() => { setOpen(false); onDelete(); }}>
            <Icon name="trash" className="size-4" /> Διαγραφή
          </button>
        </div>
      )}
    </div>
  );
}
