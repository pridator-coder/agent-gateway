import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'

export function ToolCallTable() {
  const { data, isPending, isError, error } = useQuery({
    queryKey: ['tool-calls'],
    queryFn: api.listToolCalls,
  })

  if (isPending) {
    return <p className="p-4 text-slate-500">Loading calls…</p>
  }

  if (isError) {
    return (
      <p className="p-4 text-red-700">
        Could not load calls: {error.message}
      </p>
    )
  }

  if (data.length === 0) {
    return (
      <p className="p-4 text-slate-500">
        No calls yet. Run the agent to see activity here.
      </p>
    )
  }

  return (
    <table className="w-full text-left text-sm">
      <thead className="border-b border-slate-300">
        <tr>
          <th className="py-2 pr-4">Time</th>
          <th className="py-2 pr-4">Tool</th>
          <th className="py-2 pr-4">Verdict</th>
          <th className="py-2">Reason</th>
        </tr>
      </thead>
      <tbody>
        {data.map((call) => (
          <tr key={call.id} className="border-b border-slate-100">
            <td className="py-2 pr-4 tabular-nums">
              {new Date(call.requested_at).toLocaleTimeString()}
            </td>
            <td className="py-2 pr-4 font-medium">{call.tool_name}</td>
            <td className="py-2 pr-4">{call.verdict}</td>
            <td className="py-2 text-slate-600">{call.reason ?? '—'}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}