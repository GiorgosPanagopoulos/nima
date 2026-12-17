// Minimal stroke icons (24x24), inlined so the app needs no icon CDN.
const P: Record<string, string> = {
  general: "M4 5h16v14H4zM8 9h8M8 13h8M8 17h5",
  greece: "M5 21V4M5 4h13l-2.5 4L18 12H5",
  "greek-politics": "M4 21h16M6 18V10M10 18V10M14 18V10M18 18V10M3 10l9-6 9 6z",
  international: "M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18",
  defence: "M12 3l8 3v6c0 4.5-3.5 8-8 9-4.5-1-8-4.5-8-9V6z",
  "greek-turkish": "M3 17c3-2 6-2 9 0s6 2 9 0M3 12c3-2 6-2 9 0s6 2 9 0M12 3v6",
  economy: "M4 19h16M6 16l4-5 3 3 5-7M15 7h3v3",
  energy: "M13 2L5 14h6l-1 8 8-12h-6z",
  "tech-ai": "M8 8h8v8H8zM5 10h3M5 14h3M16 10h3M16 14h3M10 5v3M14 5v3M10 16v3M14 16v3",
  eu: "M12 4l.6 1.8h1.9l-1.5 1.1.6 1.8L12 7.6l-1.6 1.1.6-1.8-1.5-1.1h1.9zM5 12h14M5 16h14M5 20h14",
  migration: "M4 12h13M13 7l5 5-5 5M4 6v12",
  balkans: "M3 18l5-8 4 5 3-4 6 7zM16 6a2 2 0 100 .1",
  "middle-east": "M12 3c-4 4-4 8 0 11 4-3 4-7 0-11zM5 21h14M7 17h10",
  society: "M8 11a3 3 0 100-6 3 3 0 000 6zM16 11a3 3 0 100-6 3 3 0 000 6zM3 20c0-3 2.5-5 5-5s5 2 5 5M13 20c0-3 1.5-5 3-5s5 2 5 5",
  "east-med-naval": "M4 15h16l-2 4H6zM12 4v11M12 4l6 7h-6M3 21c2-1 4-1 6 0s4 1 6 0 4-1 6 0",
  sports: "M12 3a9 9 0 100 18 9 9 0 000-18zM12 7l4 3-1.5 5h-5L8 10z",
  health: "M12 20s-8-4.5-8-10a4.5 4.5 0 018-2.8A4.5 4.5 0 0120 10c0 5.5-8 10-8 10zM9 11h6M12 8v6",
  culture: "M4 4h16v6a8 8 0 01-16 0zM9 9h.01M15 9h.01M9 13c1.5 1.5 4.5 1.5 6 0",
  environment: "M5 21c0-9 5-15 15-16-1 10-7 15-15 16zM5 21l8-8",
  science: "M12 12a2 2 0 100-.1M4 12c0-2 3.6-4 8-4s8 2 8 4-3.6 4-8 4-8-2-8-4zM8 5c1.7-1 5 1.6 6.9 5.5S16.7 19 15 20s-5-1.6-6.9-5.5S6.3 6 8 5z",
  "tourism-shipping": "M3 17h18l-3 4H6zM6 17V9h12v8M9 9V5h6v4",
};
const FALLBACK = "M5 5h14v14H5zM9 9h6v6H9z";

export function TopicIcon({ id, className = "size-5" }: { id: string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round"
      strokeLinejoin="round" className={className} aria-hidden>
      <path d={P[id] ?? FALLBACK} />
    </svg>
  );
}

const UI: Record<string, string> = {
  briefings: "M5 4h11l3 3v13H5zM8 9h8M8 13h8M8 17h5",
  new: "M12 5v14M5 12h14",
  topics: "M4 5h7v7H4zM13 5h7v7h-7zM4 14h7v6H4zM13 14h7v6h-7z",
  sources: "M5 19a1 1 0 100-.1M5 12a7 7 0 017 7M5 5a14 14 0 0114 14",
  eye: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 9a3 3 0 100 6 3 3 0 000-6z",
  bell: "M6 16V11a6 6 0 0112 0v5l2 2H4zM10 20a2 2 0 004 0",
  mail: "M3 6h18v12H3zM3 7l9 6 9-6",
  check: "M5 12l5 5 9-10",
  print: "M7 8V4h10v4M5 8h14v8h-3v4H8v-4H5zM8 14h8",
  settings: "M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1M15 4v4M9 10v4M17 16v4",
  ask: "M4 5h16v11H9l-5 4zM10 9a2 2 0 113 1.7c-.6.4-1 .8-1 1.3M12 14h.01",
  spark: "M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6",
  user: "M12 12a4 4 0 100-8 4 4 0 000 8zM4 21c0-4 3.6-7 8-7s8 3 8 7",
  lock: "M6 11h12v10H6zM8 11V8a4 4 0 018 0v3M12 15v2",
  trash: "M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3",
  download: "M12 4v11M7 10l5 5 5-5M5 20h14",
  more: "M5 12h.01M12 12h.01M19 12h.01",
  select: "M4 4h7v7H4zM13 6h7M13 9h5M4 13h7v7H4zM6 16.5l1.5 1.5 2.5-3M13 15h7M13 18h5",
};

export function Icon({ name, className = "size-5" }: { name: keyof typeof UI | string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round"
      strokeLinejoin="round" className={className} aria-hidden>
      <path d={UI[name] ?? FALLBACK} />
    </svg>
  );
}
