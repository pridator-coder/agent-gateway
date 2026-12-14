// export function SessionDetail() {
//   return <h1>Session Detail</h1>;
// }

import { Link, useParams } from "react-router";
import { useToolCalls } from "../api/hooks";
import { ErrorBox, Loading } from "../components/QueryStatus";
import { ToolCallTable } from "../components/ToolCallTable";

export function SessionDetail() {
  // The :sessionId segment of the route. Typed as possibly undefined
  // because the hook can't know which route rendered this component.
  const { sessionId } = useParams<{ sessionId: string }>();
  const calls = useToolCalls(sessionId);

  if (calls.isPending) return <Loading what="session" />;
  if (calls.isError) return <ErrorBox error={calls.error} />;

  return (
    <section>
      <Link to="/" className="text-sm text-sky-700 hover:underline">Back to live feed</Link>
      <h1 className="mt-2 mb-4 text-xl font-semibold">
        Session <span className="font-mono">{sessionId}</span>
      </h1>
      {calls.data.length === 0 ? (
        <p className="text-zinc-500">This session has no recorded tool calls.</p>
      ) : (
        <ToolCallTable calls={calls.data} showSession={false} />
      )}
    </section>
  );
}