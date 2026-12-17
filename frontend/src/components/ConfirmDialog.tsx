import { useEffect, useRef, useState } from "react";

/** Modal confirm for destructive actions. Renders nothing while closed. */
export default function ConfirmDialog({ open, title, body, confirmLabel, onConfirm, onClose }: {
  open: boolean; title: string; body: React.ReactNode; confirmLabel: string;
  onConfirm: () => Promise<void>; onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) { setError(null); d.showModal(); }
    if (!open && d.open) d.close();
  }, [open]);

  const confirm = async () => {
    setBusy(true);
    setError(null);
    try { await onConfirm(); onClose(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="confirm-title"
      className="m-auto w-[min(92vw,440px)] rounded-2xl border border-line bg-card p-0 text-ink shadow-2xl backdrop:bg-black/60 backdrop:backdrop-blur-sm">
      <div className="flex flex-col gap-3 p-6">
        <h2 id="confirm-title" className="m-0 text-lg font-semibold text-ink-strong">{title}</h2>
        <div className="text-sm text-ink-soft">{body}</div>
        {error && <p role="alert" className="m-0 text-sm text-high">Σφάλμα: {error}</p>}
        <div className="mt-2 flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose} disabled={busy}>Άκυρο</button>
          <button type="button" autoFocus onClick={confirm} disabled={busy}
            className="btn border border-high/50 bg-high-bg font-semibold text-high hover:brightness-110">
            {busy ? "Διαγραφή…" : confirmLabel}
          </button>
        </div>
      </div>
    </dialog>
  );
}
