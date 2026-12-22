"""What the agent is told when it asks how its call went.

Pure, like the engine: it takes a tool call and its approval (if any)
and describes the outcome. The router fetches those two rows from the
database and hands them in; the tests hand in simple stand-ins.

Three statuses cover everything the agent needs to know:
  pending   still waiting for a reviewer; ask again later
  completed the tool ran; here is the result (or a tool error)
  refused   the tool did not run and will not run
"""
from dataclasses import dataclass
from typing import Any, Literal

from app.policy_engine import DEFAULT_PUBLIC_REASONS
from app.proxy import TOOL_FAILED_MESSAGE

Status = Literal["pending", "completed", "refused"]

WAITING_MESSAGE = "Waiting for a reviewer to decide."
DENIED_MESSAGE = "A reviewer declined this action."
EXPIRED_MESSAGE = "No reviewer responded in time, so this action was not run."


@dataclass(frozen=True)
class AgentView:
    status: Status
    message: str | None = None
    result: dict[str, Any] | None = None
    error: str | None = None


def describe_outcome(call: Any, approval: Any | None) -> AgentView:
    """call is a ToolCall row; approval is its Approval row, or None.

    The reviewer's name and note never appear here: like a policy's
    internal reason, they are for people, not for the agent.
    """
    if call.verdict == "block":
        return AgentView(status="refused", message=DEFAULT_PUBLIC_REASONS["block"])

    if call.verdict == "require_approval":
        if approval is None:
            return AgentView(status="pending", message=WAITING_MESSAGE)
        if approval.status == "approved":
            return AgentView(
                status="completed",
                result=approval.result,
                error=TOOL_FAILED_MESSAGE if approval.error else None,
            )
        if approval.status == "denied":
            return AgentView(status="refused", message=DENIED_MESSAGE)
        return AgentView(status="refused", message=EXPIRED_MESSAGE)

    # allow or redact: the tool ran when the call arrived.
    return AgentView(
        status="completed",
        result=call.result,
        error=TOOL_FAILED_MESSAGE if call.error else None,
    )