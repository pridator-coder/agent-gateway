import { NavLink, Outlet, useNavigate } from "react-router";
import { useLiveEvents, useLogout, useMe, usePendingApprovals } from "../api/hooks";

const links = [
  { to: "/", label: "Live feed", end: true },
  { to: "/approvals", label: "Approvals" },
  { to: "/policies", label: "Policies" },
  { to: "/metrics", label: "Metrics" },
];

// Rendered once around every page. <Outlet /> is where the matched child
// route draws, so the nav stays mounted while only the page swap.
export function Layout() {
  // Same query as the approvals page, so this costs no extra requests.
  const pending = usePendingApprovals();
  const waiting = pending.data?.length ?? 0;

  // Called here because the Layout stays mounted on every page:
  // one connection per tab, opened once.
  const live = useLiveEvents();

  const me = useMe();
  const logout = useLogout();
  const navigate = useNavigate();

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
          <span
            className={`ml-auto flex items-center gap-1.5 text-xs ${live ? "text-green-700" : "text-zinc-500"}`}
            title={live ? "Updates arrive as they happen" : "Reconnecting to live updates"}
          >
            <span className={`h-2 w-2 rounded-full ${live ? "bg-green-500" : "bg-zinc-400"}`} />
            {live ? "Live" : "Reconnecting…"}
          </span>
          {me.data && (
            <span className="flex items-center gap-3 text-sm">
              <span className="text-zinc-600">
                {me.data.username} <span className="text-zinc-400">· {me.data.role}</span>
              </span>
              <button
                type="button"
                onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/login", { replace: true }) })}
                className="text-zinc-500 hover:text-zinc-900"
              >
                Log out
              </button>
            </span>
          )}
        </nav>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">
        <Outlet />
      </main>
    </div>
  );
}