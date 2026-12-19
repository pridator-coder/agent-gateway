import { useState } from "react";
import { Link } from "react-router";
import { useDecideApproval, usePendingApprovals } from "../api/hooks";
import type { PendingApproval } from "../api/types";
import { ErrorBox, Loading } from "../components/QueryStatus";

const REVIEWER_KEY = "reviewer-name";

function waitingFor(iso: string): string {
  const minutes = Math.floor((Date.now() - new Date(iso).getTime()) / 60_000);
  if (minutes < 1) return "less than a minute";
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} h`;
  return `${Math.floor(hours / 24)} d`;
}

export function ApprovalQueue() {
  const pending = usePendingApprovals();

  // The initializer function runs once, on first render, so localStorage
  // is read once rather than on every render.
  const [reviewer, setReviewer] = useState(() => localStorage.getItem(REVIEWER_KEY) ?? "");

  function changeReviewer(name: string) {
    setReviewer(name);
    // Saved here, in the event handler, not in a useEffect: the save is a
    // direct result of typing, so it belongs with the typing.
    localStorage.setItem(REVIEWER_KEY, name);
  }

  if (pending.isPending) return <Loading what="approvals" />;
  if (pending.isError) return <ErrorBox error={pending.error} />;

  return (
    <section>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-xl font-semibold">Approvals</h1>
        <div>
          <label htmlFor="reviewer" className="mb-1 block text-sm font-medium">Reviewing as</label>
          <input
            id="reviewer"
            className="rounded border border-zinc-300 px-2 py-1.5 focus:border-zinc-900 focus:outline-none"
            value={reviewer}
            onChange={(e) => changeReviewer(e.target.value)}
            placeholder="Your name"
          />
        </div>
      </div>

      {pending.data.length === 0 ? (
        <p className="text-zinc-500">Nothing waiting. Calls held by a policy for review will appear here.</p>
      ) : (
        <ul className="space-y-4">
          {pending.data.map((item) => (
            // Each card owns its note and its own mutation, so deciding one
            // card never disables or clears the others.
            <ApprovalCard key={item.id} item={item} reviewer={reviewer.trim()} />
          ))}
        </ul>
      )}
    </section>
  );
}

function ApprovalCard({ item, reviewer }: { item: PendingApproval; reviewer: string }) {
  const [note, setNote] = useState("");
  const decide = useDecideApproval();

  const canDecide = reviewer !== "" && !decide.isPending;
  // decide.variables is what was passed to mutate(), so the card knows
  // which button was clicked while the request is in flight.
  const deciding = decide.isPending ? decide.variables?.decision : undefined;

  function submit(decision: "approve" | "deny") {
    decide.mutate({ tool_call_id: item.id, decision, reviewer, note: note.trim() || null });
  }

  return (
    <li className="rounded border border-zinc-200 p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="font-mono font-medium">{item.tool_name}</span>
        <span className="text-sm text-zinc-500">Waiting {waitingFor(item.requested_at)}</span>
      </div>

      <p className="mt-1 text-sm text-zinc-600">
        Held by <span className="font-medium">{item.policy_name ?? "a policy"}</span>
        {" · "}
        <Link to={`/sessions/${item.session_id}`} className="text-sky-700 hover:underline">
          session {item.session_id}
        </Link>
      </p>

      <pre className="mt-3 overflow-x-auto rounded bg-zinc-50 p-3 text-sm">
        {JSON.stringify(item.arguments, null, 2)}
      </pre>

      {item.reason && <p className="mt-2 text-sm text-zinc-500">{item.reason}</p>}

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <input
          aria-label="Note"
          className="min-w-0 flex-1 rounded border border-zinc-300 px-2 py-1.5 text-sm focus:border-zinc-900 focus:outline-none"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="Note for the audit log (optional)"
        />
        <button
          type="button"
          disabled={!canDecide}
          onClick={() => submit("deny")}
          className="rounded border border-zinc-300 px-3 py-1.5 text-sm hover:bg-zinc-50 disabled:opacity-50"
        >
          {deciding === "deny" ? "Denying…" : "Deny"}
        </button>
        <button
          type="button"
          disabled={!canDecide}
          onClick={() => submit("approve")}
          className="rounded bg-zinc-900 px-3 py-1.5 text-sm text-white hover:bg-zinc-700 disabled:opacity-50"
        >
          {deciding === "approve" ? "Approving…" : "Approve"}
        </button>
      </div>

      {reviewer === "" && (
        <p className="mt-2 text-sm text-zinc-500">Enter your name above to approve or deny.</p>
      )}
      {decide.isError && (
        <p role="alert" className="mt-2 text-sm text-red-700">{decide.error.message}</p>
      )}
    </li>
  );
}