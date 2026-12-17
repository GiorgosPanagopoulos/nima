import { api } from "../api/client";
import type { AppConfig } from "../api/types";
import { useAsync } from "./useAsync";

// Server config rarely changes: fetch once per page load and share it.
let cached: Promise<AppConfig> | undefined;

export function loadConfig(): Promise<AppConfig> {
  cached ??= api.config().catch((e: Error) => { cached = undefined; throw e; });
  return cached;
}

export function useConfig() {
  return useAsync(loadConfig, []);
}

/** Developer hints (CLI commands, .env keys) only in dev builds. */
export const DEV = import.meta.env.DEV;
