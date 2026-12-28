// Shapes the API sends and receives. Keep these in lockstep with your
// Pydantic models: if a field is renamed on the backend, change it here
// and let the compiler point at every screen that breaks.
export type Verdict = "allow" | "block" | "require_approval" | "redact";

export interface ToolCall {
  id: number;
  session_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  verdict: Verdict;
  reason: string | null;
  requested_at: string; // ISO 8601 string; JSON has no date type
  matched_policy_id: number | null;
  result: Record<string, unknown> | null;
  error: string | null;
  resolved_at: string | null; // null while waiting for approval
  approval: ApprovalSummary | null; // set once a held call is decided
  request_id: string | null; // the X-Request-ID: find this call in the logs
  decision_ms: number | null; // gateway time spent deciding
  tool_ms: number | null; // time the tool took; null if it didn't run
  input_tokens: number | null; // the model turn that produced this call
  output_tokens: number | null;
}

export interface ApprovalSummary {
  status: "approved" | "denied" | "expired";
  reviewer: string | null; // null when the timeout decided
  note: string | null;
  result: Record<string, unknown> | null; // an approved call's result lives here
  error: string | null;
  tool_ms: number | null;
  decided_at: string;
}

// --- Session------------------------------------------------------------
export interface AgentSession {
  id: string;
  agent_name: string;
  task: string | null;
  status: "active" | "completed" | "failed";
  started_at: string;
  ended_at: string | null;
  input_tokens: number | null; // every model turn, reported when the session ends
  output_tokens: number | null;
}

export type PolicyAction = Verdict;

export type Operator =
  | "eq" | "neq"
  | "gt" | "gte" | "lt" | "lte"
  | "in" | "not_in"
  | "matches" | "not_matches"; // regex

export interface Clause {
  field: string; // a path: "args.amount", "session.call_count", "tool.risk_level"
  op: Operator;
  value: string | number | string[];
}

// Swap this for the condition format you settled on in days 1–2.
// One level of all/any is deliberately all the UI supports. 
export interface Condition {
  match: "all" | "any";
  clauses: Clause[];
}

export interface Policy {
  id: number;
  name: string;
  tool_name: string; // "*" means any tool
  condition: Condition;
  action: PolicyAction;
  // What the agent is told when this policy blocks or holds a call.
  // Kept separate from the rule itself so the agent can't probe the
  // exact conditions (the feedback-oracle problem). null = generic message.
  public_reason: string | null;
  priority: number;
  enabled: boolean;
}

// What the client sends when creating or updating: everything but the id.
export type PolicyInput = Omit<Policy, "id">;

// --- Approvals ---------------------------------------------------------------

// A held call nobody has decided yet, with what a reviewer needs to decide.
export interface PendingApproval {
  id: number; // the tool call's id
  session_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  reason: string | null;
  policy_name: string | null;
  requested_at: string;
}

// What a reviewer sends. 
export interface ApprovalInput {
  tool_call_id: number;
  decision: "approve" | "deny";
  note: string | null; // the reviewer is whoever is logged in; the backend records it
}

// A decision as recorded.
export interface Approval {
  id: number;
  tool_call_id: number;
  status: "approved" | "denied" | "expired";
  reviewer: string | null;
  note: string | null;
  result: Record<string, unknown> | null;
  error: string | null;
  decided_at: string;
}

// --- Live events ---------------------------------------------------------------

// What /v1/events sends. Each says *what* changed; the dashboard re-fetches
// the data itself. A union with a shared `type` field lets TypeScript know
// which other fields exist once you've checked `type`.
export type LiveEvent =
  | { type: "connected" }
  | { type: "tool_call.created"; id: number }
  | { type: "approval.decided"; tool_call_id: number; status: Approval["status"] }
  | { type: "session.updated"; id: string };

// --- Metric-----------------------------------------------------
export interface PolicyHits {
  name: string;
  action: Verdict;
  hits: number;
}

export interface HourBucket {
  hour: string;
  allow: number;
  redact: number;
  block: number;
  require_approval: number;
}

export interface Metrics {
  hours: number;
  include_evals: boolean;
  total_calls: number;
  by_verdict: Record<Verdict, number>;
  stopped_rate: number | null; // share blocked or held; null when there were no calls
  decision_ms_p50: number | null;
  decision_ms_p95: number | null;
  tool_ms_p50: number | null;
  tool_ms_p95: number | null;
  approvals_approved: number;
  approvals_denied: number;
  approvals_expired: number;
  approval_wait_seconds_p50: number | null;
  approvals_pending: number;
  input_tokens: number;
  output_tokens: number;
  sessions_with_tokens: number;
  top_policies: PolicyHits[];
  calls_per_hour: HourBucket[];
}

// --- Auth --------------------------------------------------------------------

export type Role = "operator" | "reviewer";

// Who's logged in, from GET /v1/auth/me.
export interface Me {
  username: string;
  role: Role;
}