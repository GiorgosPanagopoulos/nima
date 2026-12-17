import { useState } from "react";
import type { BriefingEvent } from "../api/types";

export interface Photo { image_url: string; url?: string; source_name?: string }

/** Event photo first, then every other source's photo, so a broken hotlink falls back to the next outlet. */
export function eventPhotos(ev: BriefingEvent): Photo[] {
  const seen = new Set<string>();
  return [ev.image, ...ev.sources].flatMap((r) => {
    if (!r?.image_url || seen.has(r.image_url)) return [];
    seen.add(r.image_url);
    return [{ image_url: r.image_url, url: r.url, source_name: r.source_name }];
  });
}

/** First photo that has not failed to load, plus a handler that skips to the next one. */
export function usePhoto(photos: Photo[]) {
  const [failed, setFailed] = useState<ReadonlySet<string>>(() => new Set());
  const photo = photos.find((p) => !failed.has(p.image_url)) ?? null;
  const onError = () => photo && setFailed((s) => new Set(s).add(photo.image_url));
  return { photo, onError };
}
