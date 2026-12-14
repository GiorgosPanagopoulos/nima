import { NavLink, Outlet, useLocation } from "react-router";
import { api } from "../api/client";
import { Icon } from "../lib/icons";
import { useAsync } from "../lib/useAsync";

const NAV = [
  { to: "/briefings", label: "Briefings", icon: "briefings" },
  { to: "/new", label: "Νέο briefing", icon: "new" },
  { to: "/topics", label: "Θεματικές", icon: "topics" },
  { to: "/notifications", label: "Ειδοποιήσεις", icon: "bell" },
  { to: "/sources", label: "Πηγές", icon: "sources" },
];

export default function Layout() {
  const { pathname } = useLocation();
  const cfg = useAsync(() => api.config(), []);

  return (
    <div className="flex min-h-screen flex-wrap">
      <div className="nima-backdrop" aria-hidden />
      <nav
        aria-label="Κύριο μενού"
        className="sticky top-0 flex h-screen max-w-[260px] flex-[1_1_220px] flex-col gap-1 border-r border-line bg-nav/85 px-4 py-6 text-[#c9d2e0] backdrop-blur max-md:static max-md:h-auto max-md:max-w-none max-md:flex-row max-md:flex-wrap max-md:items-center max-md:border-r-0 max-md:border-b max-md:py-3"
      >
        <NavLink to="/" className="group flex items-center gap-2.5 px-2 pb-6 hover:no-underline max-md:pb-0 max-md:pr-4">
          <span className="relative flex size-8 items-center justify-center rounded-lg bg-gold text-lg font-bold text-bg shadow-[0_0_24px_-4px_rgb(201_162_39/.7)] transition-transform group-hover:rotate-6">
            N
          </span>
          <span className="text-xl font-bold tracking-wide text-ink">Nima</span>
        </NavLink>
        {NAV.map((n) => (
          <NavLink
            key={n.to}
            to={n.to}
            className={({ isActive }) =>
              `group relative flex items-center gap-3 rounded-lg px-3 py-2.5 transition-colors hover:no-underline ${
                isActive ? "bg-gold/15 font-semibold text-white" : "text-[#e8ecf2] hover:bg-white/5 hover:text-white"
              }`
            }
          >
            {({ isActive }) => (
              <>
                <span
                  className={`absolute top-2 bottom-2 left-0 w-0.5 rounded-full bg-gold transition-all duration-300 max-md:hidden ${
                    isActive ? "opacity-100" : "scale-y-0 opacity-0"
                  }`}
                />
                <Icon name={n.icon} className={`size-[18px] transition-colors ${isActive ? "text-gold" : "text-ink-muted group-hover:text-ink"}`} />
                {n.label}
              </>
            )}
          </NavLink>
        ))}
        {cfg.data && (
          <div className="mt-auto flex flex-col gap-1.5 rounded-lg border border-line bg-card/60 p-3 font-mono text-[11px] text-ink-muted max-md:hidden">
            <span className="flex items-center gap-2"><span className="live-dot" /> API online</span>
            <span>AI · {cfg.data.llm_model}</span>
            <span>Email · {cfg.data.email_configured ? (cfg.data.scheduler_enabled ? "ενεργό, με πρόγραμμα" : "ενεργό") : "μη ρυθμισμένο"}</span>
            <span>Κοινοποίηση · {cfg.data.social_sharing_enabled ? "ενεργή" : "ανενεργή"}</span>
          </div>
        )}
        {cfg.error && (
          <div className="mt-auto flex items-center gap-2 font-mono text-[11px] text-high max-md:hidden">
            <span className="size-2 rounded-full bg-high" /> API offline
          </div>
        )}
      </nav>
      <main key={pathname} className="fade-in min-w-0 flex-[999_1_560px] px-10 py-8 max-md:px-4 max-md:py-6">
        <Outlet />
      </main>
    </div>
  );
}
