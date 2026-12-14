export function Loading({ what }: { what: string }) {
  return <p className="text-zinc-500">Loading {what}…</p>;
}

export function ErrorBox({ error }: { error: Error }) {
  return (
    <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-red-800">
      {error.message}
    </div>
  );
}