import { NavLink, Outlet } from "react-router";
import { usePendingApprovals } from "../api/hooks";

const links = [
  { to: "/", label: "Live feed", end: true },
  { to: "/approvals", label: "Approvals" },
  { to: "/policies", label: "Policies" },
];

// Rendered once around every page. <Outlet /> is where the matched child
// route draws, so the nav stays mounted while only the page swaps.
export function Layout() {
  // Same query as the approvals page, so this costs no extra requests.
  const pending = usePendingApprovals();
  const waiting = pending.data?.length ?? 0;

  return (
    <div className="min-h-screen bg-white text-zinc-900">
      <header className="border-b border-zinc-200">
        <nav className="mx-auto flex max-w-6xl items-center gap-6 px-6 py-3">
          <span className="font-semibold">Agent gateway</span>
          {links.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.end}
              className={({ isActive }) =>
                isActive ? "text-zinc-900 underline underline-offset-4" : "text-zinc-500 hover:text-zinc-900"
              }
            >
              {l.label}
              {l.to === "/approvals" && waiting > 0 && (
                <span className="ml-1.5 rounded-full bg-amber-100 px-1.5 py-0.5 text-xs font-medium text-amber-900">
                  {waiting}
                </span>
              )}
            </NavLink>
          ))}
        </nav>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">
        <Outlet />
      </main>
    </div>
  );
}