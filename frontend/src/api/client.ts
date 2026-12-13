const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
    this.name = 'ApiError'
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })

  if (!response.ok) {
    let message = response.statusText
    try {
      const body = await response.json()
      message = body.detail ?? message
    } catch {
      // response body was not JSON; keep the status text
    }
    throw new ApiError(response.status, message)
  }

  return response.json() as Promise<T>
}

export const api = {
  listToolCalls: () => request<ToolCall[]>('/v1/tool-calls'),
  createToolCall: (payload: ToolCallRequest) =>
    request<ToolCall>('/v1/tool-calls', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
}