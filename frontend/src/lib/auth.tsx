import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, UNAUTHORIZED } from "../api/client";
import type { AuthUser } from "../api/types";

interface AuthState {
  loading: boolean;
  error?: Error;
  enabled: boolean;
  user: AuthUser | null;
  reload: () => Promise<void>;
  logout: () => Promise<void>;
}

const Ctx = createContext<AuthState>({
  loading: true, enabled: false, user: null, reload: async () => undefined, logout: async () => undefined,
});

async function clearPrivateCaches() {
  // Offline copies must not outlive the session on a shared device
  if ("caches" in window) for (const k of await caches.keys()) if (k.startsWith("nima-api")) await caches.delete(k);
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<Omit<AuthState, "reload" | "logout">>({ loading: true, enabled: false, user: null });

  const reload = useCallback(async () => {
    try {
      const me = await api.me();
      setState({ loading: false, enabled: me.auth_enabled, user: me.user });
    } catch (e) {
      setState({ loading: false, enabled: false, user: null, error: e as Error });
    }
  }, []);

  const logout = useCallback(async () => {
    await api.logout().catch(() => undefined);
    await clearPrivateCaches();
    setState((s) => ({ ...s, user: null }));
  }, []);

  useEffect(() => {
    void reload();
    const expired = () => setState((s) => (s.enabled ? { ...s, user: null } : s));
    window.addEventListener(UNAUTHORIZED, expired);
    return () => window.removeEventListener(UNAUTHORIZED, expired);
  }, [reload]);

  return <Ctx.Provider value={{ ...state, reload, logout }}>{children}</Ctx.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => useContext(Ctx);
