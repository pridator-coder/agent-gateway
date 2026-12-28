import { Link } from "react-router";
import { useMe, usePolicies } from "../api/hooks";
import { ErrorBox, Loading } from "../components/QueryStatus";
import { VerdictBadge } from "../components/VerdictBadge";

export function PolicyList() {
  const policies = usePolicies();
  const isOperator = useMe().data?.role === "operator";

  if (policies.isPending) return <Loading what="policies" />;
  if (policies.isError) return <ErrorBox error={policies.error} />;

  // Sort a copy: never mutate data you got from the query cache.
  const sorted = [...policies.data].sort((a, b) => a.priority - b.priority);

  return (
    <section>
      <div className="mb-4 flex items-baseline justify-between">
        <h1 className="text-xl font-semibold">Policies</h1>
        {isOperator && (
          <Link to="/policies/new" className="rounded bg-zinc-900 px-3 py-1.5 text-sm text-white hover:bg-zinc-700">
          New policy
        </Link>
        )}
      </div>
      {sorted.length === 0 ? (
        <p className="text-zinc-500">No policies yet. Every call is allowed until you add one.</p>
      ) : (
        <table className="w-full text-left text-sm">
          <thead className="border-b border-zinc-200 text-zinc-500">
            <tr>
              <th className="py-2 pr-4 font-medium">Priority</th>
              <th className="py-2 pr-4 font-medium">Name</th>
              <th className="py-2 pr-4 font-medium">Tool</th>
              <th className="py-2 pr-4 font-medium">Action</th>
              <th className="py-2 font-medium">Status</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((p) => (
              <tr key={p.id} className="border-b border-zinc-100">
                <td className="py-2 pr-4 tabular-nums">{p.priority}</td>
                <td className="py-2 pr-4">
                  <Link to={`/policies/${p.id}`} className="text-sky-700 hover:underline">{p.name}</Link>
                </td>
                <td className="py-2 pr-4 font-mono">{p.tool_name}</td>
                <td className="py-2 pr-4"><VerdictBadge verdict={p.action} /></td>
                <td className="py-2 text-zinc-600">{p.enabled ? "On" : "Off"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}