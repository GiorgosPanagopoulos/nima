import { useCallback, useEffect, useSyncExternalStore } from "react";
import { api } from "../api/client";
import type { FollowedStory } from "../api/types";

// Tiny shared store so the nav badge, briefing cards and the Παρακολουθώ page stay in sync.
let state: FollowedStory[] | undefined;
const subs = new Set<() => void>();
const emit = () => subs.forEach((f) => f());
const set = (s: FollowedStory[]) => { state = s; emit(); };

let inflight: Promise<void> | undefined;

export function refreshFollows() {
  inflight ??= api.follows().then(set).catch(() => undefined).finally(() => { inflight = undefined; });
  return inflight;
}

export function useFollows() {
  const follows = useSyncExternalStore((cb) => { subs.add(cb); return () => subs.delete(cb); }, () => state);
  useEffect(() => { if (!state) void refreshFollows(); }, []);

  const follow = useCallback(async (briefingId: string, s: number, e: number) => {
    const f = await api.follow(briefingId, s, e);
    set([f, ...(state ?? []).filter((x) => x.id !== f.id)]);
  }, []);
  const unfollow = useCallback(async (id: string) => {
    await api.unfollow(id);
    set((state ?? []).filter((x) => x.id !== id));
  }, []);
  const markSeen = useCallback(async (id: string) => {
    const f = await api.markSeen(id);
    set((state ?? []).map((x) => (x.id === id ? f : x)));
  }, []);

  return { follows, follow, unfollow, markSeen, unseen: (follows ?? []).reduce((n, f) => n + f.unseen, 0) };
}
