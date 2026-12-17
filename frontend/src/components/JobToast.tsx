import { Link, useLocation } from "react-router";
import { dismissJob, friendlyError, friendlyStatus, useBriefingJob } from "../lib/briefingJob";

/** App-wide status of a briefing being generated in the background. The Νέο briefing page shows its own. */
export default function JobToast() {
  const { pathname } = useLocation();
  const { job, finished, lost } = useBriefingJob();
  if (pathname === "/new") return null;

  const box = "card pop fixed right-4 bottom-4 z-40 flex max-w-sm items-center gap-3 px-4 py-3 text-sm shadow-lg max-md:right-3 max-md:left-3 max-md:bottom-[calc(5rem+env(safe-area-inset-bottom))] max-md:max-w-none";
  const close = (
    <button type="button" onClick={dismissJob} aria-label="Κλείσιμο" className="ml-auto flex size-8 shrink-0 items-center justify-center rounded-md text-ink-muted hover:text-ink">
      <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" aria-hidden><path d="M6 6l12 12M18 6L6 18" /></svg>
    </button>
  );

  if (finished?.status === "done" && finished.briefing_id) {
    return (
      <div role="status" className={box}>
        <span className="size-2.5 shrink-0 rounded-full bg-ok" aria-hidden />
        <span className="text-ink">Το briefing είναι έτοιμο.</span>
        <Link to={`/briefings/${finished.briefing_id}`} onClick={dismissJob} className="font-semibold">Άνοιγμα</Link>
        {close}
      </div>
    );
  }
  if (finished || lost) {
    return (
      <div role="alert" className={box}>
        <span className="size-2.5 shrink-0 rounded-full bg-high" aria-hidden />
        <span className="text-ink">{lost ? "Η δημιουργία του briefing διακόπηκε." : friendlyError(finished!.error)}</span>
        <Link to="/new" onClick={dismissJob} className="shrink-0 font-semibold">Ξανά</Link>
        {close}
      </div>
    );
  }
  if (job) {
    return (
      <Link to="/new" className={`${box} text-ink hover:no-underline`} aria-live="polite">
        <span className="size-4 shrink-0 animate-spin rounded-full border-2 border-line-strong border-t-accent" aria-hidden />
        <span>{friendlyStatus(job).title}</span>
        <span className="ml-auto font-mono text-xs text-accent tabular-nums">{job.percent}%</span>
      </Link>
    );
  }
  return null;
}
