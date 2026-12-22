import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useMetrics } from "../api/hooks";
import type { Metrics } from "../api/types";
import { ErrorBox, Loading } from "../components/QueryStatus";
import { VerdictBadge } from "../components/VerdictBadge";

const WINDOWS = [
  { hours: 1, label: "Last hour" },
  { hours: 24, label: "Last 24 hours" },
  { hours: 168, label: "Last 7 days" },
];

// The same colours as the verdict badges, so the chart reads at a glance.
const VERDICT_COLOURS = {
  allow: "#16a34a",
  redact: "#0284c7",
  require_approval: "#d97706",
  block: "#dc2626",
};

const hourLabel = new Intl.DateTimeFormat(undefined, { weekday: "short", hour: "2-digit", minute: "2-digit" });

function ms(value: number | null) {
  if (value === null) return "–";
  return value < 0.1 ? "<0.1 ms" : `${value.toFixed(1)} ms`;
}

function duration(seconds: number | null) {
  if (seconds === null) return "–";
  if (seconds < 60) return `${seconds.toFixed(0)} s`;
  return `${(seconds / 60).toFixed(1)} min`;
}

export function MetricsPage() {
  const [hours, setHours] = useState(24);
  const [includeEvals, setIncludeEvals] = useState(false);
  const metrics = useMetrics(hours, includeEvals);

  return (
    <section>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-xl font-semibold">Metrics</h1>
        <div className="flex flex-wrap items-center gap-4 text-sm">
          <select
            aria-label="Time window"
            className="rounded border border-zinc-300 px-2 py-1.5"
            value={hours}
            onChange={(e) => setHours(Number(e.target.value))}
          >
            {WINDOWS.map((w) => <option key={w.hours} value={w.hours}>{w.label}</option>)}
          </select>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={includeEvals} onChange={(e) => setIncludeEvals(e.target.checked)} />
            Include evaluation runs
          </label>
        </div>
      </div>

      {metrics.isPending ? (
        <Loading what="metrics" />
      ) : metrics.isError ? (
        <ErrorBox error={metrics.error} />
      ) : metrics.data.total_calls === 0 ? (
        <p className="text-zinc-500">No tool calls in this window. Run the agent and they’ll show up here.</p>
      ) : (
        <MetricsBody m={metrics.data} />
      )}
    </section>
  );
}

function Stat({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="rounded border border-zinc-200 p-4">
      <div className="text-sm text-zinc-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
      {detail && <div className="mt-1 text-xs text-zinc-500">{detail}</div>}
    </div>
  );
}

function MetricsBody({ m }: { m: Metrics }) {
  const decided = m.approvals_approved + m.approvals_denied + m.approvals_expired;
  const chartData = m.calls_per_hour.map((b) => ({ ...b, label: hourLabel.format(new Date(b.hour)) }));

  return (
    <div className="space-y-8">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat
          label="Tool calls"
          value={m.total_calls.toLocaleString()}
          detail={`${m.by_verdict.allow} allowed · ${m.by_verdict.redact} redacted`}
        />
        <Stat
          label="Stopped"
          value={m.stopped_rate === null ? "–" : `${Math.round(m.stopped_rate * 100)}%`}
          detail={`${m.by_verdict.block} blocked · ${m.by_verdict.require_approval} held for approval`}
        />
        <Stat
          label="Gateway decision time"
          value={ms(m.decision_ms_p50)}
          detail={`median · p95 ${ms(m.decision_ms_p95)}`}
        />
        <Stat
          label="Approvals"
          value={`${decided} decided`}
          detail={`${m.approvals_approved} approved · ${m.approvals_denied} denied · ${m.approvals_expired} expired · ${m.approvals_pending} waiting`}
        />
        <Stat
          label="Reviewer response time"
          value={duration(m.approval_wait_seconds_p50)}
          detail="median, from request to decision"
        />
        <Stat
          label="Tool run time"
          value={ms(m.tool_ms_p50)}
          detail={`median · p95 ${ms(m.tool_ms_p95)}`}
        />
        <Stat
          label="Tokens"
          value={(m.input_tokens + m.output_tokens).toLocaleString()}
          detail={
            m.sessions_with_tokens === 0
              ? "none reported yet (the scripted model reports none)"
              : `${m.input_tokens.toLocaleString()} in · ${m.output_tokens.toLocaleString()} out · ${m.sessions_with_tokens} sessions`
          }
        />
      </div>

      <div>
        <h2 className="mb-3 font-medium">Calls per hour</h2>
        <div className="h-72 rounded border border-zinc-200 p-4">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="label" tick={{ fontSize: 12 }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
              <Tooltip />
              <Legend />
              {/* stackId puts the four bars on top of each other: one column per hour */}
              <Bar dataKey="allow" name="Allowed" stackId="verdict" fill={VERDICT_COLOURS.allow} />
              <Bar dataKey="redact" name="Redacted" stackId="verdict" fill={VERDICT_COLOURS.redact} />
              <Bar dataKey="require_approval" name="Held" stackId="verdict" fill={VERDICT_COLOURS.require_approval} />
              <Bar dataKey="block" name="Blocked" stackId="verdict" fill={VERDICT_COLOURS.block} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div>
        <h2 className="mb-3 font-medium">Policies doing the most work</h2>
        <table className="w-full max-w-2xl text-left text-sm">
          <thead className="border-b border-zinc-200 text-zinc-500">
            <tr>
              <th className="py-2 pr-4 font-medium">Policy</th>
              <th className="py-2 pr-4 font-medium">Action</th>
              <th className="py-2 font-medium">Calls decided</th>
            </tr>
          </thead>
          <tbody>
            {m.top_policies.map((p) => (
              <tr key={p.name} className="border-b border-zinc-100">
                <td className="py-2 pr-4">{p.name}</td>
                <td className="py-2 pr-4"><VerdictBadge verdict={p.action} /></td>
                <td className="py-2 tabular-nums">{p.hits}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}