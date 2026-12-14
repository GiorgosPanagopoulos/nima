export function Loading({ label = "Φόρτωση…" }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 py-10 text-ink-muted">
      <span className="size-5 animate-spin rounded-full border-2 border-line-strong border-t-gold" aria-hidden />
      {label}
    </div>
  );
}

export function ErrorBox({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#5c1d22] bg-high-bg px-4 py-3 text-sm text-high">
      <span>Σφάλμα: {error.message}</span>
      {onRetry && <button className="btn-secondary h-9" onClick={onRetry}>Ξανά</button>}
    </div>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="card px-6 py-10 text-center text-ink-muted">{children}</div>;
}
