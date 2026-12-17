import { useState } from "react";
import type { Briefing } from "../api/types";

interface Row { label: string; value: number; hint?: string }

/** Horizontal bars, single hue (magnitude), direct value labels, hover highlight + tooltip. */
function Bars({ title, rows, unit }: { title: string; rows: Row[]; unit: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <figure className="card rise m-0 flex flex-col gap-3 p-5" style={{ "--i": 4 } as React.CSSProperties}>
      <figcaption className="tech-label">{title}</figcaption>
      <ul className="m-0 flex list-none flex-col gap-2 p-0" role="list">
        {rows.map((r, i) => (
          <li
            key={r.label}
            className="grid grid-cols-[minmax(0,9rem)_1fr_2.5rem] items-center gap-3 text-sm max-sm:grid-cols-[minmax(0,7rem)_1fr_2rem]"
            onMouseEnter={() => setHover(i)}
            onMouseLeave={() => setHover(null)}
            title={`${r.label}: ${r.value} ${unit}${r.hint ? ` · ${r.hint}` : ""}`}
          >
            <span className={`truncate transition-colors ${hover === i ? "text-ink-strong" : "text-ink-soft"}`}>{r.label}</span>
            <span className="relative h-3 rounded-full bg-chip">
              <span
                className="bar-grow absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-sea to-accent transition-[filter] duration-200"
                style={{ width: `${(r.value / max) * 100}%`, filter: hover !== null && hover !== i ? "saturate(.35) opacity(.55)" : "none", "--i": i } as React.CSSProperties}
              />
            </span>
            <span className="text-right font-mono text-ink-strong tabular-nums">{r.value}</span>
          </li>
        ))}
      </ul>
    </figure>
  );
}

export default function Insights({ b }: { b: Briefing }) {
  const topics: Row[] = b.sections.map((s) => ({ label: s.topic_name, value: s.events.length }));

  // Articles per outlet, each cited article counted once across sections
  const seen = new Set<string>();
  const counts = new Map<string, number>();
  for (const s of b.sections) for (const e of s.events) for (const r of e.sources) {
    if (seen.has(r.article_id)) continue;
    seen.add(r.article_id);
    counts.set(r.source_name, (counts.get(r.source_name) ?? 0) + 1);
  }
  const sorted = [...counts].sort((a, b) => b[1] - a[1]);
  const top = sorted.slice(0, 7).map(([label, value]) => ({ label, value }));
  const rest = sorted.slice(7);
  if (rest.length) top.push({ label: "Άλλες", value: rest.reduce((n, [, v]) => n + v, 0), hint: rest.map(([l]) => l).join(", ") } as Row);

  if (topics.length < 2 && top.length < 2) return null;
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {topics.length >= 2 && <Bars title="Γεγονότα ανά θεματική" rows={topics} unit="γεγονότα" />}
      {top.length >= 2 && <Bars title="Άρθρα ανά μέσο" rows={top} unit="άρθρα" />}
    </div>
  );
}
