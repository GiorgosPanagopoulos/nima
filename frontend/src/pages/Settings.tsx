import { Navigate, NavLink, useParams } from "react-router";
import { Icon } from "../lib/icons";
import { useAuth } from "../lib/auth";
import { useConfig } from "../lib/config";
import Account from "./Account";
import Notifications from "./Notifications";
import Page, { EmbeddedContext, Title } from "./Page";
import Sources from "./Sources";
import Topics from "./Topics";

export const SETTINGS_TABS = [
  { id: "topics", label: "Θεματικές", icon: "topics", Component: Topics },
  { id: "notifications", label: "Ειδοποιήσεις", icon: "bell", Component: Notifications },
  { id: "sources", label: "Πηγές", icon: "sources", Component: Sources },
] as const;

// Shown only when accounts are on (shared server)
const ACCOUNT_TAB = { id: "account", label: "Λογαριασμός", icon: "user", Component: Account } as const;

function SystemStatus() {
  const cfg = useConfig();
  if (cfg.error) {
    return (
      <div role="alert" className="flex items-center gap-2 rounded-lg border border-high/40 bg-high-bg px-4 py-3 text-sm text-high">
        Ο server δεν απαντά. Έλεγξε ότι τρέχει το backend.
      </div>
    );
  }
  if (!cfg.data) return null;
  const c = cfg.data;
  return (
    <div className="flex flex-wrap items-center gap-x-6 gap-y-1.5 rounded-lg border border-line bg-card/60 px-4 py-3 font-mono text-xs text-ink-muted">
      <span className="flex items-center gap-2"><span className="live-dot" /> Σε λειτουργία</span>
      <span>AI · {c.llm_model}</span>
      <span>Email · {c.email_configured ? (c.scheduler_enabled ? "ενεργό, με πρόγραμμα" : "ενεργό") : "μη ρυθμισμένο"}</span>
    </div>
  );
}

export default function Settings() {
  const { tab } = useParams();
  const { user } = useAuth();
  const tabs = user ? [...SETTINGS_TABS, ACCOUNT_TAB] : SETTINGS_TABS;
  const current = tabs.find((t) => t.id === tab);
  if (!current) return <Navigate to="/settings/topics" replace />;
  const { Component } = current;

  return (
    <Page>
      <header className="flex flex-col gap-4">
        <Title>Ρυθμίσεις</Title>
        <SystemStatus />
        <div role="tablist" aria-label="Ρυθμίσεις" className="flex gap-1 overflow-x-auto border-b border-line">
          {tabs.map((t) => (
            <NavLink
              key={t.id}
              to={`/settings/${t.id}`}
              role="tab"
              aria-selected={t.id === current.id}
              className={({ isActive }) =>
                `relative flex min-h-11 shrink-0 items-center gap-2 px-4 text-sm max-sm:px-2.5 transition-colors hover:no-underline ${
                  isActive ? "font-semibold text-ink-strong" : "text-ink-muted hover:text-ink-strong"
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon name={t.icon} className={`size-[18px] ${isActive ? "text-accent" : ""}`} />
                  {t.label}
                  <span className={`absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-accent transition-opacity ${isActive ? "opacity-100" : "opacity-0"}`} />
                </>
              )}
            </NavLink>
          ))}
        </div>
      </header>
      <section role="tabpanel" aria-label={current.label}>
        <EmbeddedContext.Provider value={true}>
          <Component key={current.id} />
        </EmbeddedContext.Provider>
      </section>
    </Page>
  );
}
