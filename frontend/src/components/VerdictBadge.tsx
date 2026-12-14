import type { Verdict } from "../api/types";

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

// Record<Verdict, ...> means adding a verdict to the union is a compile
// error here until you give it a style and a label.
export function VerdictBadge({ verdict }: { verdict: Verdict }) {
  return (
    <span className={`rounded px-2 py-0.5 text-xs font-medium ${styles[verdict]}`}>
      {labels[verdict]}
    </span>
  );
}