import { NavLink, Outlet } from "react-router";

const NAV = [
  { to: "/briefings", label: "Briefings" },
  { to: "/ask", label: "Ερώτηση" },
  { to: "/new", label: "Νέο briefing" },
  { to: "/sources", label: "Πηγές" },
  { to: "/topics", label: "Θεματικές" },
];

export default function Layout() {
  return (
    <div className="flex min-h-screen flex-wrap">
      <nav
        aria-label="Κύριο μενού"
        className="flex max-w-[260px] flex-[1_1_220px] flex-col gap-1 border-r border-line bg-nav px-4 py-6 text-[#c9d2e0] max-md:max-w-none max-md:flex-row max-md:flex-wrap max-md:items-center max-md:border-r-0 max-md:border-b max-md:py-3"
      >
        <NavLink to="/" className="flex items-center gap-2.5 px-2 pb-6 hover:no-underline max-md:pb-0 max-md:pr-4">
          <span className="flex size-8 items-center justify-center rounded-lg bg-gold text-lg font-bold text-bg">N</span>
          <span className="text-xl font-bold tracking-wide text-ink">Nima</span>
        </NavLink>
        {NAV.map((n) => (
          <NavLink
            key={n.to}
            to={n.to}
            className={({ isActive }) =>
              `rounded-lg px-3 py-2.5 hover:no-underline ${
                isActive ? "bg-gold/18 font-semibold text-white" : "text-[#e8ecf2] hover:bg-white/5 hover:text-white"
              }`
            }
          >
            {n.label}
          </NavLink>
        ))}
      </nav>
      <main className="min-w-0 flex-[999_1_560px] px-10 py-8 max-md:px-4 max-md:py-6">
        <Outlet />
      </main>
    </div>
  );
}
