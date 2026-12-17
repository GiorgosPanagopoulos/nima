import { useCountUp } from "../lib/useCountUp";

export default function StatTile({ label, value, accent, i = 0 }: { label: string; value: number; accent?: boolean; i?: number }) {
  const v = useCountUp(value);
  return (
    <div className="rise relative overflow-hidden rounded-[10px] border border-line bg-card/80 px-4 py-3.5 backdrop-blur" style={{ "--i": i } as React.CSSProperties}>
      <div className="tech-label">{label}</div>
      <div className={`font-mono text-[28px] font-bold tabular-nums ${accent ? "text-high" : "text-ink-strong"}`}>{v}</div>
      <span className="absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-transparent via-accent/50 to-transparent" />
    </div>
  );
}
