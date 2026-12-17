import { NavLink, Outlet, useLocation } from "react-router";
import { api } from "../api/client";
import { useAuth } from "../lib/auth";
import { useFollows } from "../lib/follows";
import { Icon } from "../lib/icons";
import JobToast from "./JobToast";
import Logo from "./Logo";
import { useTheme } from "../lib/theme";
import { useAsync } from "../lib/useAsync";

const NAV = [
  { to: "/briefings", label: "Briefings", short: "Briefings", icon: "briefings" },
  { to: "/ask", label: "Ερώτηση", short: "Ερώτηση", icon: "ask" },
  { to: "/new", label: "Νέο briefing", short: "Νέο", icon: "new" },
  { to: "/following", label: "Παρακολουθώ", short: "Παρακολουθώ", icon: "eye" },
  { to: "/topics", label: "Θεματικές", short: "Θέματα", icon: "topics" },
  { to: "/notifications", label: "Ειδοποιήσεις", short: "Ειδοποιήσεις", icon: "bell" },
  { to: "/sources", label: "Πηγές", short: "Πηγές", icon: "sources" },
];
const MOBILE = NAV.filter((n) => n.to !== "/topics" && n.to !== "/sources"); // these two live in the mobile top bar

function Badge({ n }: { n: number }) {
  if (!n) return null;
  return <span key={n} className="pop rounded-full bg-gold px-1.5 font-mono text-[11px] leading-[18px] font-bold text-bg">{n > 99 ? "99+" : n}</span>;
}

function ThemeButton({ className = "" }: { className?: string }) {
  const { theme, toggle } = useTheme();
  const light = theme === "light";
  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={light ? "Σκούρο θέμα" : "Φωτεινό θέμα"}
      title={light ? "Σκούρο θέμα" : "Φωτεινό θέμα"}
      className={`flex size-11 items-center justify-center rounded-lg text-ink-soft transition-colors hover:bg-ink/5 hover:text-gold ${className}`}
    >
      <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" aria-hidden>
        {light
          ? <path d="M20 14.5A8 8 0 119.5 4a6.5 6.5 0 0010.5 10.5z" />
          : <path d="M12 4V2M12 22v-2M4 12H2M22 12h-2M5.6 5.6L4.2 4.2M19.8 19.8l-1.4-1.4M5.6 18.4l-1.4 1.4M19.8 4.2l-1.4 1.4M12 8a4 4 0 100 8 4 4 0 000-8z" />}
      </svg>
    </button>
  );
}

function HomeLogo() {
  return (
    <NavLink to="/" aria-label="Nima, αρχική" className="group hover:no-underline">
      <Logo />
    </NavLink>
  );
}

export default function Layout() {
  const { pathname } = useLocation();
  const cfg = useAsync(() => api.config(), []);
  const { unseen } = useFollows();
  const { user } = useAuth();
  const nav = user ? [...NAV, { to: "/account", label: "Λογαριασμός", short: "Λογαριασμός", icon: "user" }] : NAV;

  return (
    <div className="flex min-h-dvh">
      <div className="nima-backdrop" aria-hidden />

      {/* Desktop sidebar */}
      <nav aria-label="Κύριο μενού" className="sticky top-0 hidden h-dvh w-[240px] shrink-0 flex-col gap-1 border-r border-line bg-nav/85 px-4 py-6 backdrop-blur md:flex">
        <div className="flex items-center justify-between px-2 pb-6">
          <HomeLogo />
          <ThemeButton />
        </div>
        {nav.map((n) => (
          <NavLink
            key={n.to}
            to={n.to}
            className={({ isActive }) =>
              `group relative flex min-h-11 items-center gap-3 rounded-lg px-3 transition-colors hover:no-underline ${
                isActive ? "bg-gold/15 font-semibold text-ink-strong" : "text-ink hover:bg-ink/5 hover:text-ink-strong"
              }`
            }
          >
            {({ isActive }) => (
              <>
                <span className={`absolute top-2 bottom-2 left-0 w-0.5 rounded-full bg-gold transition-all duration-300 ${isActive ? "opacity-100" : "scale-y-0 opacity-0"}`} />
                <Icon name={n.icon} className={`size-[18px] transition-colors ${isActive ? "text-gold" : "text-ink-muted group-hover:text-ink"}`} />
                {n.label}
                {n.to === "/following" && <span className="ml-auto"><Badge n={unseen} /></span>}
              </>
            )}
          </NavLink>
        ))}
        {cfg.data && (
          <div className="mt-auto flex flex-col gap-1.5 rounded-lg border border-line bg-card/60 p-3 font-mono text-[11px] text-ink-muted">
            <span className="flex items-center gap-2"><span className="live-dot" /> Σε λειτουργία</span>
            <span>AI · {cfg.data.llm_model}</span>
            <span>Email · {cfg.data.email_configured ? (cfg.data.scheduler_enabled ? "ενεργό, με πρόγραμμα" : "ενεργό") : "μη ρυθμισμένο"}</span>
          </div>
        )}
        {cfg.error && (
          <div className="mt-auto flex items-center gap-2 rounded-lg border border-high/40 bg-high-bg p-3 text-xs text-high">
            Ο server δεν απαντά. Έλεγξε ότι τρέχει το backend.
          </div>
        )}
      </nav>

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile top bar */}
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-line bg-nav/85 px-4 py-2 backdrop-blur md:hidden" style={{ paddingTop: "max(.5rem, env(safe-area-inset-top))" }}>
          <HomeLogo />
          <div className="flex items-center">
            <NavLink to="/topics" aria-label="Θεματικές" className="flex size-11 items-center justify-center rounded-lg text-ink-soft hover:text-gold">
              <Icon name="topics" />
            </NavLink>
            <NavLink to="/sources" aria-label="Πηγές" className="flex size-11 items-center justify-center rounded-lg text-ink-soft hover:text-gold">
              <Icon name="sources" />
            </NavLink>
            {user && (
              <NavLink to="/account" aria-label="Λογαριασμός" className="flex size-11 items-center justify-center rounded-lg text-ink-soft hover:text-gold">
                <Icon name="user" />
              </NavLink>
            )}
            <ThemeButton />
          </div>
        </header>

        <main key={pathname} className="fade-in min-w-0 flex-1 px-10 py-8 max-md:px-4 max-md:pt-5 max-md:pb-28">
          <Outlet />
        </main>
      </div>

      <JobToast />

      {/* Mobile bottom nav */}
      <nav aria-label="Κύριο μενού" className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-line bg-nav/95 backdrop-blur md:hidden" style={{ paddingBottom: "env(safe-area-inset-bottom)" }}>
        {MOBILE.map((n) => (
          <NavLink
            key={n.to}
            to={n.to}
            className={({ isActive }) =>
              `relative flex min-h-16 flex-col items-center justify-center gap-1 text-[11px] hover:no-underline ${isActive ? "text-gold" : "text-ink-muted"}`
            }
          >
            {({ isActive }) => (
              <>
                <span className={`absolute top-0 h-0.5 w-8 rounded-full bg-gold transition-opacity ${isActive ? "opacity-100" : "opacity-0"}`} />
                <span className="relative">
                  <Icon name={n.icon} className="size-6" />
                  {n.to === "/following" && unseen > 0 && <span className="absolute -top-1.5 -right-2.5"><Badge n={unseen} /></span>}
                </span>
                {n.short}
              </>
            )}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
