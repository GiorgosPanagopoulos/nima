import type { BriefingEvent } from "../api/types";
import { eventPhotos } from "../lib/photos";

/** Photo strip for a section; each tile jumps to its event card. Hidden with fewer than 3 photos. */
export default function Mosaic({ events, anchor }: { events: BriefingEvent[]; anchor: (i: number) => string }) {
  const all = events.flatMap((e, i) => { const p = eventPhotos(e)[0]; return p ? [{ e, i, src: p.image_url }] : []; });
  if (all.length < 3) return null;
  // big tile (2x2) + 2 or 4 small ones fill the 4-column grid without holes
  const tiles = all.slice(0, all.length >= 5 ? 5 : 3);
  return (
    <div data-n={tiles.length} className="grid auto-rows-[110px] grid-cols-4 gap-2 data-[n=3]:grid-cols-3 max-sm:grid-cols-2">
      {tiles.map(({ e, i, src }, k) => (
        <a
          key={i}
          href={`#${anchor(i)}`}
          className={`rise group relative overflow-hidden rounded-xl border border-line hover:no-underline ${k === 0 ? "col-span-2 row-span-2" : ""}`}
          style={{ "--i": k } as React.CSSProperties}
        >
          <img src={src} alt="" loading="lazy" referrerPolicy="no-referrer" className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-110" onError={(ev) => (ev.currentTarget.parentElement!.style.display = "none")} />
          <span className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/20 to-transparent" />
          <span className={`absolute right-2 bottom-2 left-2 line-clamp-2 font-semibold text-white ${k === 0 ? "text-base" : "text-xs"}`}>{e.synthesis.title}</span>
        </a>
      ))}
    </div>
  );
}
