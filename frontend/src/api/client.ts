import type { AgentSession, Approval, ApprovalInput, Me, Metrics, PendingApproval, Policy, PolicyInput, ToolCall } from "./types"
export const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// fetch() only rejects on network failure. A 404 or 422 "succeeds", so
// without this check the UI would try to render an error body as data.
export class ApiError extends Error {
  status: number; // 0 when the gateway couldn't be reached at all
  requestId: string | null; // quote this when reporting a problem
  constructor(status: number, message: string, requestId: string | null = null) {
    super(message);
    this.status = status;
    this.requestId = requestId;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      ...init,
      // Send the login cookie. Without this, a request to another origin
      // (the API on :8000, from the dashboard on :5173) leaves cookies behind.
      credentials: "include",
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    // fetch only throws when there's no response at all: the backend is
    // down, the address is wrong, or the network is gone.
    throw new ApiError(0, "Can't reach the gateway. Is the backend running?");
  }
  // Readable only because the backend lists it in COR****pose_headers.
  const requestId = res.headers.get("X-Request-ID");

  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      // FastAPI puts a string in detail for HTTPException,
      // and a list of field errors for a 422.
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail))
        message = body.detail
          // Pydantic prefixes custom messages with "Value error, ", which reads badly.
          .map((e: { loc: string[]; msg: string }) => `${e.loc.slice(1).join(".")}: ${e.msg.replace(/^Value error, /, "")}`)
          .join("; ");
    } catch {
      // body was not JSON; keep the status line
    }
    throw new ApiError(res.status, message, requestId);
  }

  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

function query(params: Record<string, string | undefined>) {
  const entries = Object.entries(params).filter(
    (e): e is [string, string] => e[1] !== undefined,
  );
  return entries.length ? `?${new URLSearchParams(entries)}` : "";
}
export const api = {
  login: (username: string, password: string) =>
    request<Me>("/v1/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  logout: () => request<void>("/v1/auth/logout", { method: "POST" }),
  me: () => request<Me>("/v1/auth/me"),

  listToolCalls: (sessionId?: string) =>
    request<ToolCall[]>(`/v1/tool-calls${query({ session_id: sessionId })}`),

  listPolicies: () => request<Policy[]>("/v1/policies"),
  getPolicy: (id: number) => request<Policy>(`/v1/policies/${id}`),
  createPolicy: (input: PolicyInput) =>
    request<Policy>("/v1/policies", { method: "POST", body: JSON.stringify(input) }),
  updatePolicy: (id: number, input: PolicyInput) =>
    request<Policy>(`/v1/policies/${id}`, { method: "PUT", body: JSON.stringify(input) }),

  getMetrics: (hours: number, includeEvals: boolean) =>
    request<Metrics>(`/v1/metrics${query({ hours: String(hours), include_evals: String(includeEvals) })}`),

  getSession: (id: string) => request<AgentSession>(`/v1/sessions/${encodeURIComponent(id)}`),

  listPendingApprovals: () => request<PendingApproval[]>("/v1/approvals/pending"),
  decideApproval: (input: ApprovalInput) =>
    request<Approval>("/v1/approvals", { method: "POST", body: JSON.stringify(input) }),
};