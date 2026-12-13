export type Verdict = 'allowed' | 'blocked' | 'pending_approval'

export interface ToolCall {
  id: number
  session_id: string
  tool_name: string
  arguments: Record<string, unknown>
  verdict: Verdict
  reason: string | null
  requested_at: string
}

export interface ToolCallRequest {
  session_id: string
  tool_name: string
  arguments: Record<string, unknown>
}