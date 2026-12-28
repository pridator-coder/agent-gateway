import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { ApiError } from "../api/client";
import { useMe } from "../api/hooks";
import { ErrorBox, Loading } from "./QueryStatus";

// Shows its children only to a logged-in user; sends anyone else to /login,
// remembering the page they wanted so they land back on it afterwards.
export function RequireAuth({ children }: { children: ReactNode }) {
  const me = useMe();
  const location = useLocation();

  if (me.isPending) return <Loading what="your account" />;
  if (me.isError) {
    if (me.error instanceof ApiError && me.error.status === 401) {
      const next = encodeURIComponent(location.pathname + location.search);
      return <Navigate to={`/login?next=${next}`} replace />;
    }
    return <div className="p-6"><ErrorBox error={me.error} /></div>;
  }
  return <>{children}</>;
}