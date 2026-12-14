// import { useQuery } from '@tanstack/react-query'
// import { api } from '../api/client'

// export function ToolCallTable() {
//   const { data, isPending, isError, error } = useQuery({
//     queryKey: ['tool-calls'],
//     queryFn: api.listToolCalls,
//   })

//   if (isPending) {
//     return <p className="p-4 text-slate-500">Loading calls…</p>
//   }

//   if (isError) {
//     return (
//       <p className="p-4 text-red-700">
//         Could not load calls: {error.message}
//       </p>
//     )
//   }

//   if (data.length === 0) {
//     return (
//       <p className="p-4 text-slate-500">
//         No calls yet. Run the agent to see activity here.
//       </p>
//     )
//   }

//   return (
//     <table className="w-full text-left text-sm">
//       <thead className="border-b border-slate-300">
//         <tr>
//           <th className="py-2 pr-4">Time</th>
//           <th className="py-2 pr-4">Tool</th>
//           <th className="py-2 pr-4">Verdict</th>
//           <th className="py-2">Reason</th>
//         </tr>
//       </thead>
//       <tbody>
//         {data.map((call) => (
//           <tr key={call.id} className="border-b border-slate-100">
//             <td className="py-2 pr-4 tabular-nums">
//               {new Date(call.requested_at).toLocaleTimeString()}
//             </td>
//             <td className="py-2 pr-4 font-medium">{call.tool_name}</td>
//             <td className="py-2 pr-4">{call.verdict}</td>
//             <td className="py-2 text-slate-600">{call.reason ?? '—'}</td>
//           </tr>
//         ))}
//       </tbody>
//     </table>
//   )
// }

import { Link } from "react-router";
import type { ToolCall } from "../api/types";
import { VerdictBadge } from "./VerdictBadge";

const time = new Intl.DateTimeFormat(undefined, { timeStyle: "medium" });

export function ToolCallTable({ calls, showSession = true }: { calls: ToolCall[]; showSession?: boolean }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-zinc-200 text-zinc-500">
          <tr>
            <th className="py-2 pr-4 font-medium">Time</th>
            <th className="py-2 pr-4 font-medium">Tool</th>
            <th className="py-2 pr-4 font-medium">Arguments</th>
            <th className="py-2 pr-4 font-medium">Verdict</th>
            <th className="py-2 pr-4 font-medium">Reason</th>
            {showSession && <th className="py-2 font-medium">Session</th>}
          </tr>
        </thead>
        <tbody>
          {calls.map((c) => (
            // key = the database id: stable, unique, and tied to this row's
            // identity. An array index would shift when new calls arrive.
            <tr key={c.id} className="border-b border-zinc-100 align-top">
              <td className="py-2 pr-4 whitespace-nowrap tabular-nums text-zinc-500">
                {time.format(new Date(c.requested_at))}
              </td>
              <td className="py-2 pr-4 font-mono">{c.tool_name}</td>
              <td className="max-w-xs truncate py-2 pr-4 font-mono text-xs text-zinc-600" title={JSON.stringify(c.arguments, null, 2)}>
                {JSON.stringify(c.arguments)}
              </td>
              <td className="py-2 pr-4"><VerdictBadge verdict={c.verdict} /></td>
              <td className="py-2 pr-4 text-zinc-600">{c.reason ?? "—"}</td>
              {showSession && (
                <td className="py-2">
                  <Link to={`/sessions/${c.session_id}`} className="text-sky-700 hover:underline">
                    {c.session_id.slice(0, 8)}
                  </Link>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}