import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { Preferences } from "../api/types";

type SaveState = "idle" | "saving" | "saved" | "error";

/** Preferences with optimistic local edits and debounced autosave. */
export function usePrefs(delay = 600) {
  const [prefs, setPrefs] = useState<Preferences>();
  const [error, setError] = useState<Error>();
  const [save, setSave] = useState<SaveState>("idle");
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  useEffect(() => {
    api.preferences().then(setPrefs).catch(setError);
    return () => clearTimeout(timer.current);
  }, []);

  const latest = useRef<Preferences>(undefined);
  latest.current = prefs;

  const update = useCallback((fn: (p: Preferences) => Preferences) => {
    const cur = latest.current;
    if (!cur) return;
    const next = fn(cur);
    latest.current = next;
    setPrefs(next);
    setSave("saving");
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      api.savePreferences(next)
        .then(() => { setSave("saved"); setError(undefined); })
        .catch((e: Error) => { setSave("error"); setError(e); });
    }, delay);
  }, [delay]);

  return { prefs, error, save, update };
}
