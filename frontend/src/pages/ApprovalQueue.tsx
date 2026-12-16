// export function ApprovalQueue() {
//   return <h1>Approval Queue</h1>;
// }

// Placeholder until the approvals backend exists (days 11–14).
// The route and nav are real now so the app's shape is settled early.
export function ApprovalQueue() {
  return (
    <section>
      <h1 className="mb-4 text-xl font-semibold">Approvals</h1>
      <p className="text-zinc-500">
        Nothing waiting. Calls held by a policy for review will appear here.
      </p>
    </section>
  );
}