"""Policy engine: pure functions only.

Nothing in this file touches the database, FastAPI, or the network.
Every function takes plain Python values and returns plain values,
so the tests can call it directly without starting anything.
"""
import operator
import re
from typing import Any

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
        # quietly answering "no match" would le******lip past an
        # amount > 5000 rule just by changing the type.
        if not (_is_number(actual) and _is_number(expected)):
            raise ConditionError(f"{field} must be a number for '{op}', got {actual!r}")
        return _COMPARISONS[op](actual, expected)

    if op in ("in", "not_in"):
        if not isinstance(expected, list):
            raise ConditionError(f"'{op}' needs a list of values, got {expected!r}")
        found = actual in expected
        return found if op == "in" else not found

    if op == "matches":
        if not isinstance(actual, str):
            raise ConditionError(f"{field} must be text for 'matches', got {actual!r}")
        try:
            return re.search(expected, actual) is not None
        except re.error as exc:
            raise ConditionError(f"invalid pattern {expected!r}: {exc}") from exc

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