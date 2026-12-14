// const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

// export class ApiError extends Error {
//   constructor(public status: number, message: string) {
//     super(message)
//     this.name = 'ApiError'
//   }
// }

// async function request<T>(path: string, options?: RequestInit): Promise<T> {
//   const response = await fetch(`${BASE_URL}${path}`, {
//     headers: { 'Content-Type': 'application/json' },
//     ...options,
//   })

//   if (!response.ok) {
//     let message = response.statusText
//     try {
//       const body = await response.json()
//       message = body.detail ?? message
//     } catch {
//       // response body was not JSON; keep the status text
//     }
//     throw new ApiError(response.status, message)
//   }

//   return response.json() as Promise<T>
// }

// export const api = {
//   listToolCalls: () => request<ToolCall[]>('/v1/tool-calls'),
//   createToolCall: (payload: ToolCallRequest) =>
//     request<ToolCall>('/v1/tool-calls', {
//       method: 'POST',
//       body: JSON.stringify(payload),
//     }),
// }

import type { Policy, PolicyInput, ToolCall } from "./types";

const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// fetch() only rejects on network failure. A 404 or 422 "succeeds", so
// without this check the UI would try to render an error body as data.
export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });

  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      // FastAPI puts a string in detail for HTTPException,
      // and a list of field errors for a 422.
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail))
        message = body.detail
          .map((e: { loc: string[]; msg: string }) => `${e.loc.slice(1).join(".")}: ${e.msg}`)
          .join("; ");
    } catch {
      // body was not JSON; keep the status line
    }
    throw new ApiError(res.status, message);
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
  listToolCalls: (sessionId?: string) =>
    request<ToolCall[]>(`/v1/tool-calls${query({ session_id: sessionId })}`),

  listPolicies: () => request<Policy[]>("/v1/policies"),
  getPolicy: (id: number) => request<Policy>(`/v1/policies/${id}`),
  createPolicy: (input: PolicyInput) =>
    request<Policy>("/v1/policies", { method: "POST", body: JSON.stringify(input) }),
  updatePolicy: (id: number, input: PolicyInput) =>
    request<Policy>(`/v1/policies/${id}`, { method: "PUT", body: JSON.stringify(input) }),
};
