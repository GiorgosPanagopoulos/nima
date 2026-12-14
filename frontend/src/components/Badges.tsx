import type { Importance, Kind } from "../api/types";

const KIND: Record<Kind, { label: string; cls: string }> = {
  fact: { label: "ΓΕΓΟΝΟΣ", cls: "bg-fact-bg text-fact" },
  estimate: { label: "ΕΚΤΙΜΗΣΗ", cls: "bg-estimate-bg text-estimate" },
  commentary: { label: "ΣΧΟΛΙΑΣΜΟΣ", cls: "bg-commentary-bg text-commentary" },
};

const IMP: Record<Importance, { label: string; cls: string }> = {
  high: { label: "Υψηλή", cls: "bg-high-bg text-high" },
  medium: { label: "Μέτρια", cls: "bg-estimate-bg text-estimate" },
  low: { label: "Χαμηλή", cls: "bg-chip text-ink-soft" },
};

export function KindBadge({ kind }: { kind: Kind }) {
  const k = KIND[kind];
  return <span className={`mr-2 rounded-full px-2 py-0.5 text-[11px] font-bold ${k.cls}`}>{k.label}</span>;
}

export function ImportanceBadge({ importance }: { importance: Importance }) {
  const i = IMP[importance];
  return <span className={`pill ${i.cls}`}>Σημασία: {i.label}</span>;
}

export function Chip({ children }: { children: React.ReactNode }) {
  return <span className="pill bg-chip text-ink-soft">{children}</span>;
}
