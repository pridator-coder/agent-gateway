"""Carrying out a decision: run the tool or don't, and mask if told to.

Pure, like the engine: given a Decision, it returns an Outcome describing
what happened. Saving that Outcome to the database is the router's job.
The tool runner is passed in as `execute`, so tests can hand it a fake
one (one that fails, say) without touching the real tools.
"""
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.policy_engine import Decision
from app.redaction import redact
from app.tools import ToolResult, UnknownToolError, execute_tool

# What the agent is told when a tool can't run. The real cause goes
# to the audit log only; exception text can reveal internals.
UNKNOWN_TOOL_MESSAGE = "This tool does not exist."
TOOL_FAILED_MESSAGE = "The tool failed to run."


@dataclass(frozen=True)
class Outcome:
    result: ToolResult | None  # what the agent receives (already masked if needed)
    reason: str  # the decision's reason, plus anything that happened after
    error: str | None = None  # internal detail, for the audit log
    public_error: str | None = None  # what the agent is told about an error
    resolved: bool = True  # False only while waiting for approval


def carry_out(
    decision: Decision,
    tool_name: str,
    arguments: dict[str, Any],
    execute: Callable[[str, dict[str, Any]], ToolResult] = execute_tool,
) -> Outcome:
    if decision.verdict == "block":
        return Outcome(result=None, reason=decision.reason)

    if decision.verdict == "require_approval":
        # Nothing runs yet. Days 11–14 add the approval queue that
        # resumes the call once a reviewer decides.
        return Outcome(result=None, reason=decision.reason, resolved=False)

    # allow or redact: the tool runs.
    try:
        result = execute(tool_name, arguments)
    except UnknownToolError:
        return Outcome(
            result=None,
            reason=decision.reason,
            error=f"Unknown tool: {tool_name}",
            public_error=UNKNOWN_TOOL_MESSAGE,
        )
    except Exception as exc:  # a broken tool must not crash the gateway
        return Outcome(
            result=None,
            reason=decision.reason,
            error=f"{type(exc).__name__}: {exc}",
            public_error=TOOL_FAILED_MESSAGE,
        )

    if decision.verdict == "redact":
        masked, count = redact(result)
        return Outcome(result=masked, reason=f"{decision.reason}; {count} value(s) redacted")

    return Outcome(result=result, reason=decision.reason)
