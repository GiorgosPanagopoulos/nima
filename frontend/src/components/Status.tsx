export function Loading({ label = "Φόρτωση…", rows = 0 }: { label?: string; rows?: number }) {
  if (rows) {
    return (
      <div role="status" aria-label={label} className="flex flex-col gap-3">
        {Array.from({ length: rows }, (_, i) => <div key={i} className="skeleton h-20 rounded-xl" />)}
      </div>
    );
  }
  return (
    <div role="status" className="flex items-center gap-3 py-10 text-ink-muted">
      <span className="size-5 animate-spin rounded-full border-2 border-line-strong border-t-accent" aria-hidden />
      {label}
    </div>
  );
}

export function ErrorBox({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return (
    <div role="alert" className="fade-in flex flex-wrap items-center justify-between gap-3 rounded-lg border border-high/40 bg-high-bg px-4 py-3 text-sm text-high">
      <span>Σφάλμα: {error.message}</span>
      {onRetry && <button className="btn-secondary h-9" onClick={onRetry}>Ξανά</button>}
    </div>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="card fade-in px-6 py-10 text-center text-ink-muted">{children}</div>;
}

export function Toggle({ checked, onChange, label, disabled }: {
  checked: boolean; onChange: (v: boolean) => void; label: string; disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative h-6 w-11 shrink-0 rounded-full border transition-colors duration-300 disabled:opacity-50 ${
        checked ? "border-accent bg-accent/80" : "border-line-strong bg-chip"
      }`}
    >
      <span className={`absolute top-0.5 left-0.5 size-[18px] rounded-full bg-white shadow transition-transform duration-300 ${checked ? "translate-x-5" : ""}`} />
    </button>
  );
}

export function SaveBadge({ state }: { state: "idle" | "saving" | "saved" | "error" }) {
  if (state === "idle") return null;
  const map = {
    saving: { t: "Αποθήκευση…", c: "text-ink-muted" },
    saved: { t: "Αποθηκεύτηκε", c: "text-fact" },
    error: { t: "Δεν αποθηκεύτηκε", c: "text-high" },
  } as const;
  const s = map[state];
  return <span key={state} className={`fade-in font-mono text-xs ${s.c}`} aria-live="polite">{s.t}</span>;
}
