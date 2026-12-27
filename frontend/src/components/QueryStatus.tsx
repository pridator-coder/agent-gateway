import { ApiError } from "../api/client";

export function Loading({ what }: { what: string }) {
  return <p className="text-zinc-500">Loading {what}…</p>;
}

export function ErrorBox({ error }: { error: Error }) {
  const requestId = error instanceof ApiError ? error.requestId : null;
  return (
    <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-red-800">
      {error.message}
      {requestId && (
        <span className="mt-1 block text-xs text-red-700">
          Reference: <span className="font-mono">{requestId}</span>
        </span>
      )}
    </div>
  );
}