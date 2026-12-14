// export function LiveFeed() {
//   return <h1>Live feed</h1>;
// }

import { useToolCalls } from "../api/hooks";
import { ErrorBox, Loading } from "../components/QueryStatus";
import { ToolCallTable } from "../components/ToolCallTable";

export function LiveFeed() {
  const calls = useToolCalls(undefined, { live: true });

  // After these two early returns TypeScript knows calls.data is defined.
  // That narrowing is the reason to check state before touching data.
  if (calls.isPending) return <Loading what="tool calls" />;
  if (calls.isError) return <ErrorBox error={calls.error} />;

  return (
    <section>
      <div className="mb-4 flex items-baseline justify-between">
        <h1 className="text-xl font-semibold">Live feed</h1>
        {/* isFetching is true during background refetches too; isPending only on first load */}
        <span className="text-xs text-zinc-500">{calls.isFetching ? "Updating…" : "Up to date"}</span>
      </div>
      {calls.data.length === 0 ? (
        <p className="text-zinc-500">No tool calls yet. Run the agent script and they’ll appear here.</p>
      ) : (
        <ToolCallTable calls={calls.data} />
      )}
    </section>
  );
}