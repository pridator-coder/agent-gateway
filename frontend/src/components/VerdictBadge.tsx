import type { ApprovalSummary, Verdict } from "../api/types";

const styles: Record<Verdict, string> = {
  allow: "bg-green-100 text-green-800",
  block: "bg-red-100 text-red-800",
  require_approval: "bg-amber-100 text-amber-900",
  redact: "bg-sky-100 text-sky-900",
};

const labels: Record<Verdict, string> = {
  allow: "Allowed",
  block: "Blocked",
  require_approval: "Needs approval",
  redact: "Redacted",
};

// Once a held call is decided, the decision is what matters to a reader.
const approvalStyles: Record<ApprovalSummary["status"], string> = {
  approved: "bg-emerald-100 text-emerald-900 ring-1 ring-emerald-400",
  denied: "bg-red-100 text-red-800",
  expired: "bg-zinc-200 text-zinc-700",
};

const approvalLabels: Record<ApprovalSummary["status"], string> = {
  approved: "Approved",
  denied: "Denied",
  expired: "Expired",
};

// Record<Verdict, ...> means adding a verdict to the union is a compile
// error here until you give it a style and a label.
export function VerdictBadge({ verdict, approval }: { verdict: Verdict; approval?: ApprovalSummary | null }) {
  if (verdict === "require_approval" && approval) {
    const by = approval.reviewer ? `by ${approval.reviewer}` : "by the timeout";
    return (
      <span
        className={`rounded px-2 py-0.5 text-xs font-medium ${approvalStyles[approval.status]}`}
        title={`Held for approval, then ${approval.status} ${by}`}
      >
        {approvalLabels[approval.status]}
      </span>
    );
  }

  return (
    <span className={`rounded px-2 py-0.5 text-xs font-medium ${styles[verdict]}`}>
      {labels[verdict]}
    </span>
  );
}