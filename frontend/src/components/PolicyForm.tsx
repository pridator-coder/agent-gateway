import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import type { Clause, Condition, Operator, Policy, PolicyAction, PolicyInput } from "../api/types";

// ---------------------------------------------------------------------------
// Form state is not the API payload. Inputs always hold strings, rows need
// stable keys, and half-typed values ("5,0") must be representable. So the
// form edits a Draft and converts to PolicyInput only on submit.
// ---------------------------------------------------------------------------

interface ClauseDraft {
  key: string; // React list key only; never sent to the API
  field: string;
  op: Operator;
  value: string;
}

interface Draft {
  name: string;
  tool_name: string;
  action: PolicyAction;
  public_reason: string;
  priority: string;
  enabled: boolean;
  match: Condition["match"];
  clauses: ClauseDraft[];
}

type Errors = Partial<Record<string, string>>;

const OPERATORS: { op: Operator; label: string }[] = [
  { op: "eq", label: "equals" },
  { op: "neq", label: "does not equal" },
  { op: "gt", label: "is greater than" },
  { op: "gte", label: "is at least" },
  { op: "lt", label: "is less than" },
  { op: "lte", label: "is at most" },
  { op: "in", label: "is one of" },
  { op: "not_in", label: "is not one of" },
  { op: "matches", label: "matches pattern" },
  { op: "not_matches", label: "does not match pattern" },
];

const ACTIONS: { action: PolicyAction; label: string; hint: string }[] = [
  { action: "allow", label: "Allow", hint: "Let the call through." },
  { action: "block", label: "Block", hint: "Refuse the call and tell the agent why." },
  { action: "require_approval", label: "Require approval", hint: "Hold the call until a reviewer decides." },
  { action: "redact", label: "Redact", hint: "Run the call, then mask sensitive values in the result." },
];

const NUMERIC_OPS: Operator[] = ["gt", "gte", "lt", "lte"];
const LIST_OPS: Operator[] = ["in", "not_in"];

function newClause(): ClauseDraft {
  return { key: crypto.randomUUID(), field: "", op: "eq", value: "" };
}

function toDraft(p?: Policy): Draft {
  if (!p) {
    return { name: "", tool_name: "", action: "block", public_reason: "", priority: "100", enabled: true, match: "all", clauses: [] };
  }
  return {
    name: p.name,
    tool_name: p.tool_name,
    action: p.action,
    public_reason: p.public_reason ?? "",
    priority: String(p.priority),
    enabled: p.enabled,
    match: p.condition.match,
    clauses: p.condition.clauses.map((c) => ({
      key: crypto.randomUUID(),
      field: c.field,
      op: c.op,
      value: Array.isArray(c.value) ? c.value.join(", ") : String(c.value),
    })),
  };
}

function parseValue(c: ClauseDraft): { value: Clause["value"] } | { error: string } {
  const raw = c.value.trim();
  if (raw === "") return { error: "Enter a value." };

  if (NUMERIC_OPS.includes(c.op)) {
    const n = Number(raw);
    return Number.isFinite(n) ? { value: n } : { error: "This comparison needs a number." };
  }
  if (LIST_OPS.includes(c.op)) {
    const items = raw.split(",").map((s) => s.trim()).filter(Boolean);
    return items.length ? { value: items } : { error: "Enter at least one value, separated by commas." };
  }
  if (c.op === "matches" || c.op === "not_matches") {
    try {
      new RegExp(raw); // close to Python's re, not identical; the backend has the final word
      return { value: raw };
    } catch {
      return { error: "This isn't a valid pattern." };
    }
  }
  // eq / neq: send numbers as numbers so 5000 and "5000" don't silently differ
  const n = Number(raw);
  return { value: Number.isFinite(n) ? n : raw };
}

// Pure function: Draft in, either a payload or errors out. Easy to unit test.
function validate(d: Draft): { input: PolicyInput } | { errors: Errors } {
  const errors: Errors = {};
  if (!d.name.trim()) errors.name = "Give the policy a name.";
  if (!d.tool_name.trim()) errors.tool_name = "Enter a tool name, or * for every tool.";
  const priority = Number(d.priority);
  if (!Number.isInteger(priority)) errors.priority = "Priority must be a whole number.";

  const clauses: Clause[] = [];
  for (const c of d.clauses) {
    if (!c.field.trim()) errors[`field:${c.key}`] = "Enter a field.";
    const parsed = parseValue(c);
    if ("error" in parsed) errors[`value:${c.key}`] = parsed.error;
    else clauses.push({ field: c.field.trim(), op: c.op, value: parsed.value });
  }

  if (Object.keys(errors).length) return { errors };
  return {
    input: {
      name: d.name.trim(),
      tool_name: d.tool_name.trim(),
      action: d.action,
      // An allowed call tells the agent nothing, so there is nothing to send.
      // A blank box becomes null, letting the backend use its generic message.
      public_reason: d.action === "allow" ? null : d.public_reason.trim() || null,
      priority,
      enabled: d.enabled,
      condition: { match: d.match, clauses },
    },
  };
}

// ---------------------------------------------------------------------------

interface Props {
  initial?: Policy;
  onSubmit: (input: PolicyInput) => void;
  saving: boolean;
  serverError: Error | null;
  readOnly?: boolean; // shown, but not editable (for reviewers)
}

const input = "w-full rounded border border-zinc-300 px-2 py-1.5 focus:border-zinc-900 focus:outline-none";
const fieldError = "mt-1 text-sm text-red-700";

export function PolicyForm({ initial, onSubmit, saving, serverError, readOnly = false }: Props) {
  // useState's initializer runs once per mount. The parent's `key` prop is
  // what remounts this form when a different policy is loaded.
  const [draft, setDraft] = useState<Draft>(() => toDraft(initial));
  const [submitted, setSubmitted] = useState(false);

  // Errors are derived from the draft on every render, not stored in state.
  // Storing them would mean keeping two pieces of state in sync by hand.
  const result = validate(draft);
  const errors: Errors = submitted && "errors" in result ? result.errors : {};

  function set<K extends keyof Draft>(field: K, value: Draft[K]) {
    // Updater form: always works from the latest state, never a stale copy.
    setDraft((d) => ({ ...d, [field]: value }));
  }

  function updateClause(key: string, patch: Partial<ClauseDraft>) {
    setDraft((d) => ({
      ...d,
      clauses: d.clauses.map((c) => (c.key === key ? { ...c, ...patch } : c)),
    }));
  }

  function removeClause(key: string) {
    setDraft((d) => ({ ...d, clauses: d.clauses.filter((c) => c.key !== key) }));
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault(); // stop the browser's full-page form post
    setSubmitted(true);
    if ("input" in result) onSubmit(result.input);
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-6">
      {readOnly && (
        <p className="rounded border border-zinc-200 bg-zinc-50 p-3 text-sm text-zinc-600">
          You can view this policy. Only operators can change policies.
        </p>
      )}
      {/* A disabled fieldset disables every input inside it in one go. */}
      <fieldset disabled={readOnly} className="space-y-6">
      {serverError && (
        <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-red-800">
          The policy wasn’t saved: {serverError.message}
        </div>
      )}

      <div>
        <label htmlFor="name" className="mb-1 block text-sm font-medium">Name</label>
        <input id="name" className={input} value={draft.name}
          onChange={(e) => set("name", e.target.value)}
          placeholder="Large refunds need approval" />
        {errors.name && <p className={fieldError}>{errors.name}</p>}
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="tool" className="mb-1 block text-sm font-medium">Tool</label>
          <input id="tool" className={`${input} font-mono`} value={draft.tool_name}
            onChange={(e) => set("tool_name", e.target.value)} placeholder="refund_payment" />
          {errors.tool_name && <p className={fieldError}>{errors.tool_name}</p>}
        </div>
        <div>
          <label htmlFor="priority" className="mb-1 block text-sm font-medium">Priority</label>
          <input id="priority" inputMode="numeric" className={input} value={draft.priority}
            onChange={(e) => set("priority", e.target.value)} />
          <p className="mt-1 text-sm text-zinc-500">Lower numbers are checked first.</p>
          {errors.priority && <p className={fieldError}>{errors.priority}</p>}
        </div>
      </div>

      <fieldset>
        <legend className="mb-2 text-sm font-medium">Conditions</legend>
        {draft.clauses.length > 1 && (
          <div className="mb-3 flex items-center gap-2 text-sm">
            Match
            <select aria-label="Match" className="rounded border border-zinc-300 px-2 py-1" value={draft.match}
              onChange={(e) => set("match", e.target.value as Draft["match"])}>
              <option value="all">all of these</option>
              <option value="any">any of these</option>
            </select>
          </div>
        )}

        {draft.clauses.length === 0 && (
          <p className="mb-3 text-sm text-zinc-500">No conditions: the policy applies to every call to this tool.</p>
        )}

        <ul className="space-y-3">
          {draft.clauses.map((c) => (
            // key = c.key, not the index: delete row 1 of 3 with index keys and
            // React reuses row 1's inputs for what was row 2.
            <li key={c.key} className="grid grid-cols-[1fr_auto_1fr_auto] items-start gap-2">
              <div>
                <input aria-label="Field" list="known-fields" className={`${input} font-mono`} value={c.field}
                  onChange={(e) => updateClause(c.key, { field: e.target.value })} placeholder="args.amount" />
                {errors[`field:${c.key}`] && <p className={fieldError}>{errors[`field:${c.key}`]}</p>}
              </div>
              <select aria-label="Operator" className="rounded border border-zinc-300 px-2 py-1.5" value={c.op}
                onChange={(e) => updateClause(c.key, { op: e.target.value as Operator })}>
                {OPERATORS.map((o) => <option key={o.op} value={o.op}>{o.label}</option>)}
              </select>
              <div>
                <input aria-label="Value" className={input} value={c.value}
                  onChange={(e) => updateClause(c.key, { value: e.target.value })}
                  placeholder={LIST_OPS.includes(c.op) ? "a, b, c" : NUMERIC_OPS.includes(c.op) ? "5000" : ""} />
                {errors[`value:${c.key}`] && <p className={fieldError}>{errors[`value:${c.key}`]}</p>}
              </div>
              <button type="button" onClick={() => removeClause(c.key)}
                className="px-2 py-1.5 text-sm text-zinc-500 hover:text-red-700">Remove</button>
            </li>
          ))}
        </ul>

        {/* Suggestions for the field box. The backend refuses any field it
            doesn't know, so these are the non-argument fields it accepts. */}
        <datalist id="known-fields">
          <option value="args." />
          <option value="session.call_count" />
          <option value="session.calls_last_minute" />
          <option value="tool.name" />
          <option value="tool.risk_level" />
        </datalist>

        <button type="button" onClick={() => set("clauses", [...draft.clauses, newClause()])}
          className="mt-3 text-sm text-sky-700 hover:underline">Add condition</button>
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-sm font-medium">When it matches</legend>
        <div className="space-y-2">
          {ACTIONS.map((a) => (
            <label key={a.action} className="flex items-start gap-2">
              <input type="radio" name="action" className="mt-1" value={a.action}
                checked={draft.action === a.action} onChange={() => set("action", a.action)} />
              <span><span className="font-medium">{a.label}</span> <span className="text-zinc-500">{a.hint}</span></span>
            </label>
          ))}
        </div>
      </fieldset>

      {/* Conditional rendering: this field only exists when it would be used. */}
      {draft.action !== "allow" && (
        <div>
          <label htmlFor="public-reason" className="mb-1 block text-sm font-medium">Message to the agent</label>
          <input id="public-reason" className={input} value={draft.public_reason}
            onChange={(e) => set("public_reason", e.target.value)}
            placeholder="This action needs review before it can go ahead." />
          <p className="mt-1 text-sm text-zinc-500">
            What the agent sees. Keep it general: naming the exact rule lets an agent work out how to get around it.
          </p>
        </div>
      )}

      <label className="flex items-center gap-2">
        <input type="checkbox" checked={draft.enabled} onChange={(e) => set("enabled", e.target.checked)} />
        Enabled
      </label>

      </fieldset>

      <div className="flex items-center gap-4 border-t border-zinc-200 pt-4">
        <button type="submit" disabled={saving || readOnly}
          className="rounded bg-zinc-900 px-4 py-2 text-white hover:bg-zinc-700 disabled:opacity-50">
          {saving ? "Saving…" : "Save policy"}
        </button>
        <Link to="/policies" className="text-zinc-600 hover:underline">Cancel</Link>
      </div>
    </form>
  );
}