import { useState } from "react";
import { TopicIcon } from "../lib/icons";

/** Photo from the original article (hotlinked, credited), or a generated placeholder so every item has a visual. */
interface Props {
  src: string | null | undefined;
  href?: string; // original article
  credit?: string; // outlet name for "Φωτ.:"
  topicId: string;
  size: "thumb" | "hero";
}

export default function EventImage({ src, href, credit, topicId, size }: Props) {
  const [failed, setFailed] = useState(false);
  const ok = src && !failed;
  const box = size === "thumb" ? "h-24 w-36 flex-[0_0_144px] max-sm:h-40 max-sm:w-full max-sm:flex-auto" : "aspect-video w-full";

  if (!ok) {
    return (
      <div className={`${box} relative flex items-center justify-center overflow-hidden rounded-lg border border-line bg-gradient-to-br from-chip via-inset to-[#16213a] text-gold/70`} aria-hidden>
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_30%_20%,rgb(201_162_39/.18),transparent_60%)]" />
        <TopicIcon id={topicId} className={size === "thumb" ? "size-8" : "size-14"} />
      </div>
    );
  }
  const img = (
    <img
      src={src}
      alt=""
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
      className="h-full w-full object-cover transition-transform duration-700 group-hover/img:scale-105"
    />
  );
  return (
    <figure className={`m-0 flex flex-col gap-1.5 ${size === "thumb" ? "flex-[0_0_144px] max-sm:flex-auto" : ""}`}>
      {href ? (
        <a href={href} target="_blank" rel="noopener noreferrer" className={`group/img block overflow-hidden rounded-lg bg-chip ${box}`} title={credit ? `Άνοιγμα άρθρου: ${credit}` : undefined}>
          {img}
        </a>
      ) : (
        <div className={`group/img overflow-hidden rounded-lg bg-chip ${box}`}>{img}</div>
      )}
      {credit && <figcaption className="font-mono text-[11px] text-ink-muted">Φωτ.: {credit}</figcaption>}
    </figure>
  );
}
