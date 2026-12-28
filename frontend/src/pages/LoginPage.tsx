import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { useLogin } from "../api/hooks";
export function LoginPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const login = useLogin();
  const navigate = useNavigate();
  const [params] = useSearchParams();

  // Only follow ?next= to a page on this site. Otherwise a crafted link,
  // like /login?next=https://evil.example, would bounce people elsewhere
  // after they log in: an "open redirect".
  const requested = params.get("next") ?? "/";
  const next = requested.startsWith("/") && !requested.startsWith("//") ? requested : "/";

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    login.mutate({ username, password }, { onSuccess: () => navigate(next, { replace: true }) });
  }

  const input = "w-full rounded border border-zinc-300 px-3 py-2 focus:border-zinc-900 focus:outline-none";

  return (
    <main className="flex min-h-screen items-center justify-center bg-zinc-50 px-6">
      <form onSubmit={handleSubmit} className="w-full max-w-sm space-y-4 rounded border border-zinc-200 bg-white p-6">
        <h1 className="text-xl font-semibold">Agent gateway</h1>
        <p className="text-sm text-zinc-500">Log in as an operator or a reviewer.</p>

        {login.isError && (
          <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
            {login.error.message}
          </div>
        )}

        <div>
          <label htmlFor="username" className="mb-1 block text-sm font-medium">Username</label>
          <input id="username" className={input} autoComplete="username" autoFocus
            value={username} onChange={(e) => setUsername(e.target.value)} />
        </div>
        <div>
          <label htmlFor="password" className="mb-1 block text-sm font-medium">Password</label>
          <input id="password" type="password" className={input} autoComplete="current-password"
            value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>

        <button type="submit" disabled={login.isPending || !username || !password}
          className="w-full rounded bg-zinc-900 px-4 py-2 text-white hover:bg-zinc-700 disabled:opacity-50">
          {login.isPending ? "Logging in…" : "Log in"}
        </button>
      </form>
    </main>
  );
}