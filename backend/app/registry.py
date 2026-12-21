"""The registry check: is this a tool we offer, and are its arguments valid?

Runs before any policy. Pure, like the engine: plain values in, a
Decision (or None) out, so the tests need no database.
"""
from dataclasses import dataclass
from typing import Any

from jsonschema import Draft202012Validator

from app.policy_engine import Decision
from app.proxy import UNKNOWN_TOOL_MESSAGE

DISABLED_TOOL_MESSAGE = "This tool is currently disabled."


@dataclass(frozen=True)
class ToolSpec:
    """A tools-table row as the check sees it: plain data."""

    name: str
    args_schema: dict[str, Any]
    enabled: bool


def spec_from_row(row: Any | None) -> ToolSpec | None:
    if row is None:
        return None
    return ToolSpec(name=row.name, args_schema=row.args_schema, enabled=row.enabled)


def _describe(error: Any) -> str:
    # error.absolute_path is where in the arguments the problem is, such as
    # ["amoun********* empty for problems with the object as a whole, like
    # a missing required field.
    where = ".".join(str(part) for part in error.absolute_path) or "arguments"
    return f"{where}: {error.message}"


def check_call(spec: ToolSpec | None, tool_name: str, arguments: dict[str, Any]) -> Decision | None:
    """Return a block Decision if the call can't proceed, or None if it can."""
    if spec is None:
        return Decision(
            verdict="block",
            reason=f"Unknown tool: {tool_name}",
            public_reason=UNKNOWN_TOOL_MESSAGE,
        )

    if not spec.enabled:
        return Decision(
            verdict="block",
            reason=f"Tool '{tool_name}' is disabled",
            public_reason=DISABLED_TOOL_MESSAGE,
        )

    # Collect every problem, not just the first, so the agent can fix
    # them all at once. Sorted so the message is the same every time.
    errors = sorted(
        Draft202012Validator(spec.args_schema).iter_errors(arguments),
        key=lambda e: [str(p) for p in e.absolute_path],
    )
    if errors:
        detail = "; ".join(_describe(e) for e in errors)
        # Unlike a policy's reason, this detail is safe to share: the schema
        # is public (GET /v1/tools), so telling the agent which argument is
        # wrong reveals nothing it couldn't read for itself.
        return Decision(
            verdict="block",
            reason=f"Invalid arguments: {detail}",
            public_reason=f"Invalid arguments: {detail}",
        )

    return None