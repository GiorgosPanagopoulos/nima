import { useEffect, useSyncExternalStore } from "react";
import { api, ApiError } from "../api/client";
import type { BriefingJob } from "../api/types";

// The running briefing survives navigation and reloads: its id lives in localStorage and the Layout keeps polling it.
const KEY = "nima.job";
const POLL_MS = 1500;

export interface JobState {
  job?: BriefingJob;
  /** Set once when the job ends; whoever shows the result calls dismiss(). */
  finished?: BriefingJob;
  lost?: boolean; // server restarted and forgot the job
}

let state: JobState = {};
const subs = new Set<() => void>();
const set = (s: JobState) => { state = s; subs.forEach((f) => f()); };
let timer: ReturnType<typeof setTimeout> | undefined;

function savedId(): string | null {
  try { return localStorage.getItem(KEY); } catch { return null; }
}
function saveId(id: string | null) {
  try { if (id) localStorage.setItem(KEY, id); else localStorage.removeItem(KEY); } catch { /* private mode */ }
}

async function poll() {
  timer = undefined;
  const id = savedId();
  if (!id) return;
  try {
    const job = await api.job(id);
    if (job.status === "done" || job.status === "error") {
      saveId(null);
      set({ finished: job });
      return;
    }
    set({ job });
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) {
      saveId(null);
      set({ lost: true });
      return;
    }
    // network hiccup: keep the last known state and retry
  }
  timer = setTimeout(poll, POLL_MS);
}

export function startJob(job: BriefingJob) {
  saveId(job.id);
  set({ job });
  clearTimeout(timer);
  timer = setTimeout(poll, POLL_MS);
}

export function dismissJob() {
  set({});
}

export function useBriefingJob(): JobState {
  const s = useSyncExternalStore((cb) => { subs.add(cb); return () => subs.delete(cb); }, () => state);
  useEffect(() => {
    if (!timer && savedId() && !state.finished) void poll();
  }, []);
  return s;
}

// ---- Plain-language progress for users ----

export function friendlyStatus(j: BriefingJob): { title: string; detail?: string } {
  switch (j.stage) {
    case "queued":
      return { title: "Ξεκινάμε…" };
    case "collect":
      return { title: "Μαζεύω τα πρόσφατα άρθρα…" };
    case "embed":
      return { title: `Διαβάζω ${j.articles} άρθρα…` };
    case "group":
      return { title: "Βρίσκω τις σημαντικές ειδήσεις…", detail: `από ${j.articles} άρθρα` };
    case "write":
      return {
        title: "Γράφω το briefing…",
        detail: j.events_total ? `${j.events_done} από ${j.events_total} ειδήσεις` : undefined,
      };
    case "save":
      return { title: "Σχεδόν έτοιμο…" };
    case "done":
      return { title: "Έτοιμο!" };
  }
}

export function friendlyError(error: string | null): string {
  if (error?.includes("no articles")) return "Δεν βρέθηκαν άρθρα για αυτή την περίοδο. Δοκίμασε μεγαλύτερη περίοδο.";
  if (error?.includes("no topics")) return "Επίλεξε τουλάχιστον μία θεματική.";
  return "Κάτι πήγε στραβά και το briefing δεν ολοκληρώθηκε. Δοκίμασε ξανά.";
}
