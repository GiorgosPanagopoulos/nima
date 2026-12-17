import { TopicIcon } from "../lib/icons";
import { type Photo, usePhoto } from "../lib/photos";

/** Small decorative photo inside a link; skips broken hotlinks, falls back to the topic icon. */
export default function Thumb({ photos, topicId = "", className = "" }: { photos: Photo[]; topicId?: string; className?: string }) {
  const { photo, onError } = usePhoto(photos);
  return (
    <span className={`relative block shrink-0 overflow-hidden rounded-lg border border-line bg-chip ${className}`} aria-hidden>
      {photo ? (
        <img key={photo.image_url} src={photo.image_url} alt="" loading="lazy" referrerPolicy="no-referrer" onError={onError}
          className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-105" />
      ) : (
        <span className="flex h-full w-full items-center justify-center bg-gradient-to-br from-chip via-inset to-[#0f3b40] text-accent/70">
          <TopicIcon id={topicId} className="size-6" />
        </span>
      )}
    </span>
  );
}
