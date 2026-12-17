import { TopicIcon } from "../lib/icons";
import { type Photo, usePhoto } from "../lib/photos";

/** Photo from the original article (hotlinked, credited); tries the next outlet's photo if one fails, else a placeholder. */
interface Props {
  photos: Photo[];
  topicId: string;
  size: "thumb" | "hero";
}

export default function EventImage({ photos, topicId, size }: Props) {
  const { photo, onError } = usePhoto(photos);
  const box = size === "thumb" ? "h-24 w-36 flex-[0_0_144px] max-sm:h-40 max-sm:w-full max-sm:flex-auto" : "aspect-video w-full";

  if (!photo) {
    return (
      <div className={`${box} relative flex items-center justify-center overflow-hidden rounded-lg border border-line bg-gradient-to-br from-chip via-inset to-[#0f3b40] text-accent/70`} aria-hidden>
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_30%_20%,color-mix(in_oklab,var(--color-accent)_18%,transparent),transparent_60%)]" />
        <TopicIcon id={topicId} className={size === "thumb" ? "size-8" : "size-14"} />
      </div>
    );
  }
  const { image_url: src, url: href, source_name: credit } = photo;
  const img = (
    <img
      key={src}
      src={src}
      alt=""
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={onError}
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
