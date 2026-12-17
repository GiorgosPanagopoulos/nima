// Nima mark: four sources (nodes) joined into one story (the N). Colour follows currentColor; satellites use the sea token.
export function LogoMark({ className = "size-8", title }: { className?: string; title?: string }) {
  return (
    <svg viewBox="0 0 100 100" className={className} role={title ? "img" : undefined} aria-label={title} aria-hidden={title ? undefined : true}>
      <g fill="none" stroke="currentColor" strokeLinecap="round">
        <path d="M26 76V26l48 48V24" strokeWidth={5.5} strokeLinejoin="round" />
        <path d="M26 26l24-12M74 74L50 86" strokeWidth={2.5} strokeOpacity={0.7} style={{ stroke: "var(--color-sea, currentColor)" }} />
      </g>
      <g fill="currentColor">
        <circle cx="50" cy="14" r="4" style={{ fill: "var(--color-sea, currentColor)" }} />
        <circle cx="50" cy="86" r="4" style={{ fill: "var(--color-sea, currentColor)" }} />
        <circle cx="26" cy="76" r="9" />
        <circle cx="26" cy="26" r="9" />
        <circle cx="74" cy="74" r="9" />
        <circle cx="74" cy="24" r="9" />
      </g>
    </svg>
  );
}

type LogoProps = { variant?: "inline" | "full"; className?: string };

// inline: mark + wordmark in a row (header). full: stacked with tagline (splash, empty states).
export default function Logo({ variant = "inline", className = "" }: LogoProps) {
  if (variant === "full") {
    return (
      <div className={`flex flex-col items-center text-center ${className}`}>
        <LogoMark className="size-20 text-accent" />
        <span className="mt-2 text-4xl leading-none font-extrabold tracking-wide text-ink-strong">Nima</span>
        <span className="mt-2 text-[11px] font-semibold tracking-[.3em] text-ink-muted">AI NEWS BRIEFINGS</span>
      </div>
    );
  }
  return (
    <span className={`flex items-center gap-2.5 ${className}`}>
      <LogoMark className="size-8 text-accent transition-transform group-hover:rotate-6" />
      <span className="text-xl font-bold tracking-wide text-ink-strong">Nima</span>
    </span>
  );
}
