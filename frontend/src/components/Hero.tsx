import type { BriefingEvent } from "../api/types";
import { TopicIcon } from "../lib/icons";
import { eventPhotos, usePhoto } from "../lib/photos";
import { ImportanceBadge } from "./Badges";

/** Top story of the briefing: large photo with gradient overlay. */
export default function Hero({ event, topicId, topicName, onOpen }: {
  event: BriefingEvent; topicId: string; topicName: string; onOpen: () => void;
}) {
  const { photo, onError } = usePhoto(eventPhotos(event));
  const img = photo?.image_url;
  return (
    <section className="rise group relative isolate overflow-hidden rounded-2xl border border-line" aria-label="Κορυφαία είδηση">
      {img ? (
        <img key={img} src={img} alt="" referrerPolicy="no-referrer" className="absolute inset-0 -z-10 h-full w-full object-cover transition-transform duration-[1.5s] ease-out group-hover:scale-105"
          onError={onError} />
      ) : (
        <div className="absolute inset-0 -z-10 flex items-center justify-end bg-gradient-to-br from-[#0f3b40] via-[#071d21] to-[#3a1a12] pr-10 text-accent/25" aria-hidden>
          <TopicIcon id={topicId} className="size-48" />
        </div>
      )}
      <div className="absolute inset-0 -z-10 bg-gradient-to-t from-[#031013] via-[#031013]/75 to-[#031013]/10" />
      <div className="flex min-h-[320px] flex-col justify-end gap-3 p-8 text-[#f2fbfa] max-sm:min-h-[260px] max-sm:p-5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full border border-white/25 bg-white/10 px-2.5 py-0.5 font-mono text-[11px] tracking-widest uppercase backdrop-blur">Κορυφαία · {topicName}</span>
          <ImportanceBadge importance={event.synthesis.importance} />
        </div>
        <h2 className="m-0 max-w-3xl text-[30px] leading-tight font-bold max-sm:text-2xl">{event.synthesis.title}</h2>
        <p className="m-0 line-clamp-2 max-w-3xl text-[15px] text-[#cfe5e1]">{event.synthesis.summary}</p>
        <div className="flex flex-wrap items-center gap-4">
          <button onClick={onOpen} className="btn-primary">Διάβασε περισσότερα</button>
          {photo?.source_name && <span className="font-mono text-[11px] text-[#a9c9c4]">Φωτ.: {photo.source_name}</span>}
        </div>
      </div>
    </section>
  );
}
