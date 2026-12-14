export default function StatTile({ label, value, accent }: { label: string; value: number | string; accent?: boolean }) {
  return (
    <div className="rounded-[10px] border border-line bg-card px-4 py-3.5">
      <div className="text-xs text-ink-muted">{label}</div>
      <div className={`text-[26px] font-bold ${accent ? "text-high" : "text-ink-strong"}`}>{value}</div>
    </div>
  );
}
