import { Link, useParams } from "react-router";
import { useSession, useToolCalls } from "../api/hooks";
import type { AgentSession, ToolCall } from "../api/types";
import { ErrorBox, Loading } from "../components/QueryStatus";
import { VerdictBadge } from "../components/VerdictBadge";

const clock = new Intl.DateTimeFormat(undefined, { timeStyle: "medium" });
const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "medium" });

const sessionStatusStyles: Record<AgentSession["status"], string> = {
  active: "bg-sky-100 text-sky-900",
  completed: "bg-zinc-200 text-zinc-700",
  failed: "bg-red-100 text-red-800",
};

// The audit trail for one session: what the agent was asked to do, then
// every call it made, in order, with what the gateway and any reviewer
// decided and what came back.
export function SessionDetail() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const session = useSession(sessionId);
  const calls = useToolCalls(sessionId, { live: true });

  if (session.isPending || calls.isPending) return <Loading what="session" />;
  if (session.isError) return <ErrorBox error={session.error} />;
  if (calls.isError) return <ErrorBox error={calls.error} />;

  // The API lists newest first, which suits a feed. A trail reads oldest
  // first. Sort a copy: never mutate data that belongs to the query cache.
  const trail = [...calls.data].sort((a, b) => a.requested_at.localeCompare(b.requested_at));

  return (
    <section className="max-w-4xl">
      <Link to="/" className="text-sm text-sky-700 hover:underline">Back to live feed</Link>
      <SessionHeader session={session.data} callCount={trail.length} />

      {trail.length === 0 ? (
        <p className="mt-6 text-zinc-500">This session hasn’t made any tool calls.</p>
      ) : (
        <ol className="mt-6 space-y-4 border-l-2 border-zinc-200 pl-6">
          {trail.map((call, index) => (
            <TrailEntry key={call.id} call={call} step={index + 1} />
          ))}
        </ol>
      )}

      {session.data.ended_at && (
        <p className="mt-6 text-sm text-zinc-500">
          Session {session.data.status} at {dateTime.format(new Date(session.data.ended_at))}.
        </p>
      )}
    </section>
  );
}

function SessionHeader({ session, callCount }: { session: AgentSession; callCount: number }) {
  return (
    <header className="mt-2">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-semibold">
          Session <span className="font-mono">{session.id}</span>
        </h1>
        <span className={`rounded px-2 py-0.5 text-xs font-medium ${sessionStatusStyles[session.status]}`}>
          {session.status === "active" ? "Running" : session.status === "completed" ? "Completed" : "Failed"}
        </span>
      </div>
      <p className="mt-1 text-sm text-zinc-500">
        {session.agent_name} · started {dateTime.format(new Date(session.started_at))} · {callCount}{" "}
        {callCount === 1 ? "call" : "calls"}
        {session.input_tokens !== null && session.output_tokens !== null && (
          <> · {session.input_tokens.toLocaleString()} tokens in, {session.output_tokens.toLocaleString()} out</>
        )}
      </p>
      {session.task && (
        <blockquote className="mt-4 rounded border-l-4 border-zinc-300 bg-zinc-50 px-4 py-3">
          <span className="block text-xs font-medium uppercase tracking-wide text-zinc-500">Task</span>
          {session.task}
        </blockquote>
      )}
    </header>
  );
}

function TrailEntry({ call, step }: { call: ToolCall; step: number }) {
  const approval = call.approval;
  // A call that ran straight away keeps its result on the call. One that
  // ran after approval keeps it on the approval, written once, when it ran.
  const result = call.result ?? approval?.result ?? null;
  const error = call.error ?? approval?.error ?? null;
  return (
    <li className="relative">
      {/* The dot on the timeline's line */}
      <span className="absolute top-1.5 -left-[31px] h-3 w-3 rounded-full border-2 border-white bg-zinc-400" />

      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="text-sm tabular-nums text-zinc-500">
          {step}. {clock.format(new Date(call.requested_at))}
        </span>
        <span className="font-mono font-medium">{call.tool_name}</span>
        <VerdictBadge verdict={call.verdict} approval={approval} />
      </div>

      <pre className="mt-2 overflow-x-auto rounded bg-zinc-50 p-3 text-sm">
        {JSON.stringify(call.arguments, null, 2)}
      </pre>

      {call.reason && <p className="mt-2 text-sm text-zinc-600">{call.reason}</p>}

      {approval && (
        <p className="mt-1 text-sm text-zinc-600">
          {approval.status === "expired"
            ? "Nobody decided in time, so it expired"
            : `${approval.status === "approved" ? "Approved" : "Denied"} by ${approval.reviewer}`}{" "}
          at {clock.format(new Date(approval.decided_at))}
          {approval.note && <> · “{approval.note}”</>}
        </p>
      )}

      {error && <p className="mt-2 text-sm text-red-700">Tool error: {error}</p>}

      <CallMetrics call={call} />

      {result && (
        <details className="mt-2 text-sm">
          <summary className="cursor-pointer text-zinc-600">Result</summary>
          <pre className="mt-1 overflow-x-auto rounded bg-zinc-50 p-3">{JSON.stringify(result, null, 2)}</pre>
        </details>
      )}
    </li>
  );
}

// The small print under each call: how long it took, what it cost, and the
// id that finds it in the gateway's logs.
function CallMetrics({ call }: { call: ToolCall }) {
  const toolMs = call.tool_ms ?? call.approval?.tool_ms ?? null;
  const parts: string[] = [];
  if (call.decision_ms !== null) parts.push(`decided in ${call.decision_ms.toFixed(1)} ms`);
  if (toolMs !== null) parts.push(`tool ran in ${toolMs.toFixed(1)} ms`);
  if (call.input_tokens !== null && call.output_tokens !== null) {
    parts.push(`${call.input_tokens.toLocaleString()} tokens in, ${call.output_tokens.toLocaleString()} out`);
  }

  if (parts.length === 0 && !call.request_id) return null;
  return (
    <p className="mt-2 text-xs text-zinc-500">
      {parts.join(" · ")}
      {call.request_id && (
        <>
          {parts.length > 0 && " · "}
          request <span className="font-mono">{call.request_id}</span>
        </>
      )}
    </p>
  );
}