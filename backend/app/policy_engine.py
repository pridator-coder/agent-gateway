"""Policy engine: pure functions only.

Nothing in this file touches the database, FastAPI, or the network.
Every function takes plain Python values and returns plain values,
so the tests can call it directly without starting anything.
"""
import operator
import re
from dataclasses import dataclass
from typing import Any, Literal

# A unique marker for "this field doesn't exist". We can't use None,
# because None is a real value an argument might have.
MISSING = object()

_COMPARISONS = {
    "gt": operator.gt,
    "gte": operator.ge,
    "lt": operator.lt,
    "lte": operator.le,
}


class ConditionError(Exception):
    """A condition couldn't be evaluated safely: wrong type, bad pattern,
    or unknown operator. The caller decides what that means (step 2)."""


def resolve_field(context: dict[str, Any], path: str) -> Any:
    """Follow a dotted path such as "args.amount" through nested dicts.

    Returns MISSING if any part of the path doesn't exist.
    """
    current: Any = context
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return MISSING
        current = current[part]
    return current


def _is_number(value: Any) -> bool:
    # In Python, bool is a subclass of int, so True > 5 runs without error.
    # A boolean is never a sensible thing to compare against a threshold.
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def evaluate_clause(clause: dict[str, Any], context: dict[str, Any]) -> bool:
    """Does one clause, such as {"field": "args.amount", "op": "gt", "value": 5000},
    hold for this call?"""
    field, op, expected = clause["field"], clause["op"], clause["value"]
    actual = resolve_field(context, field)

    # The condition is about something this call doesn't have.
    if actual is MISSING:
        return False

    if op == "eq":
        return actual == expected
    if op == "neq":
        return actual != expected

    if op in _COMPARISONS:
        # Refuse to guess. If an agent sends amount="7500" (a string),
        # quietly answering "no match" would let it slip past an
        # amount > 5000 rule just by changing the type.
        if not (_is_number(actual) and _is_number(expected)):
            raise ConditionError(f"{field} must be a number for '{op}', got {actual!r}")
        return _COMPARISONS[op](actual, expected)

    if op in ("in", "not_in"):
        if not isinstance(expected, list):
            raise ConditionError(f"'{op}' needs a list of values, got {expected!r}")
        found = actual in expected
        return found if op == "in" else not found

    if op in ("matches", "not_matches"):
        if not isinstance(actual, str):
            raise ConditionError(f"{field} must be text for '{op}', got {actual!r}")
        try:
            found = re.search(expected, actual) is not None
        except re.error as exc:
            raise ConditionError(f"invalid pattern {expected!r}: {exc}") from exc
        return found if op == "matches" else not found

    raise ConditionError(f"unknown operator {op!r}")


def evaluate_condition(condition: dict[str, Any], context: dict[str, Any]) -> bool:
    """Does a policy's whole condition hold for this call?

    condition looks like {"match": "all" | "any", "clauses": [...]}.
    context looks like {"args": {...the tool arguments...}, "session": {...}}.
    """
    clauses = condition.get("clauses", [])

    # No clauses means the policy applies to every call to its tool.
    # This must be explicit: Python's all([]) is True but any([]) is False,
    # so without this line an empty "any" policy would never match.
    if not clauses:
        return True

    results = (evaluate_clause(clause, context) for clause in clauses)
    if condition.get("match", "all") == "all":
        return all(results)
    return any(results)


# ---------------------------------------------------------------------------
# Step 2: rule matching. Everything above this line is unchanged from step 1.
# ---------------------------------------------------------------------------

Action = Literal["allow", "block", "require_approval", "redact"]

# What the agent is told when a policy has no public_reason of its own.
# Deliberately vague: the agent learns the outcome, never the rule.
DEFAULT_PUBLIC_REASONS: dict[str, str | None] = {
    "allow": None,
    "block": "This action was blocked by a security policy.",
    "require_approval": "This action needs human approval before it can go ahead.",
    "redact": None,
}


@dataclass(frozen=True)
class Rule:
    """A policy as the engine sees it: plain data, no database attached.
    The router converts each Policy row into one of these (step 3)."""

    id: int
    name: str
    tool_name: str  # "*" means every tool
    condition: dict[str, Any]
    action: Action
    priority: int
    enabled: bool = True
    public_reason: str | None = None


@dataclass(frozen=True)
class Decision:
    """The engine's answer for one tool call."""

    verdict: Action
    reason: str  # for the audit log and dashboard; may name the rule
    public_reason: str | None  # for the agent; never names the rule
    policy_id: int | None = None  # which policy decided, if any


def applies_to_tool(rule: Rule, tool_name: str) -> bool:
    return rule.tool_name == "*" or rule.tool_name == tool_name


def decide(
    rules: list[Rule],
    tool_name: str,
    context: dict[str, Any],
    default: Action = "allow",
) -> Decision:
    """Pick the verdict for one tool call.

    Rules are checked in priority order (lowest number first) and the
    first one whose condition matches decides. If none match, `default`
    applies.
    """
    candidates = sorted(
        (rule for rule in rules if rule.enabled and applies_to_tool(rule, tool_name)),
        # Two rules with the same priority would otherwise be checked in
        # whatever order the database returned them. Breaking ties by id
        # makes the outcome the same every time: the older rule wins.
        key=lambda rule: (rule.priority, rule.id),
    )

    for rule in candidates:
        try:
            matched = evaluate_condition(rule.condition, context)
        except ConditionError as exc:
            # Fail closed. We don't know whether this rule should have
            # fired, so we block rather than risk letting a dangerous
            # call through. The details go to the log, not the agent.
            return Decision(
                verdict="block",
                reason=f"Policy '{rule.name}' could not be evaluated: {exc}",
                public_reason=DEFAULT_PUBLIC_REASONS["block"],
                policy_id=rule.id,
            )
        if matched:
            return Decision(
                verdict=rule.action,
                reason=f"Matched policy '{rule.name}'",
                public_reason=rule.public_reason or DEFAULT_PUBLIC_REASONS[rule.action],
                policy_id=rule.id,
            )

    return Decision(
        verdict=default,
        reason="No policy matched; default applied",
        public_reason=DEFAULT_PUBLIC_REASONS[default],
    )