// export type Verdict = 'allowed' | 'blocked' | 'pending_approval'

// export interface ToolCall {
//   id: number
//   session_id: string
//   tool_name: string
//   arguments: Record<string, unknown>
//   verdict: Verdict
//   reason: string | null
//   requested_at: string
// }

// export interface ToolCallRequest {
//   session_id: string
//   tool_name: string
//   arguments: Record<string, unknown>
// }

// Shapes the API sends and receives. Keep these in lockstep with your
// Pydantic models: if a field is renamed on the backend, change it here
// and let the compiler point at every screen that break****
export type Verdict = "allow" | "block" | "require_approval" | "redact";

export interface ToolCall {
  id: number;
  session_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  verdict: Verdict;
  reason: string | null;
  requested_at: string; // ISO 8601 string; JSON has no date type
}

export type PolicyAction = Verdict;

export type Operator =
  | "eq" | "neq"
  | "gt" | "gte" | "lt" | "lte"
  | "in" | "not_in"
  | "matches"; // regex

export interface Clause {
  field: string; // a path such as "args.amount" or "session.call_count"
  op: Operator;
  value: string | number | string[];
}

// Swap this for the condition format you settled on in days 1–2.
// One level of all/any is deliberately all the UI support*****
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
  priority: number;
  enabled: boolean;
  public_reason: string;
}

// What the client sends when creating or updating: everything but the id.
export type PolicyInput = Omit<Policy, "id">;
