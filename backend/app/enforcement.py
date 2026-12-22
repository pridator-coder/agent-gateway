"""Enforcement: the database work around the pure policy engine.

policy_engine.py decides; this file fetches what it needs to decide.
It loads the policies, gathers facts about the session, and hands
plain values to decide(). Keeping the two apart is why the engine's
tests never need a database.
"""
from datetime import timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Policy, ToolCall
from app.policy_engine import Action, Decision, Rule, decide

# What happens when no policy matches: "allow" is a denylist (everything
# is permitted unless a policy catches it), "block" is an allowlist.
DEFAULT_VERDICT: Action = "allow"

# The window for session.calls_last_minute.
RATE_WINDOW = timedelta(seconds=60)


def load_rules(db: Session) -> list[Rule]:
    """Turn every enabled Policy row into the engine's plain Rule."""
    rows = db.query(Policy).filter(Policy.enabled.is_(True)).all()
    return [
        Rule(
            id=row.id,
            name=row.name,
            tool_name=row.tool_name,
            condition=row.condition,
            action=row.action,
            priority=row.priority,
            enabled=row.enabled,
            public_reason=row.public_reason,
        )
        for row in rows
    ]


def build_context(
    db: Session,
    session_id: str,
    arguments: dict[str, Any],
    tool_name: str,
    risk_level: str | None,
) -> dict[str, Any]:
    """Everything a condition can refer to: args.*, session.* and tool.*"""
    in_session = db.query(func.count(ToolCall.id)).filter(ToolCall.session_id == session_id)

    previous_calls = in_session.scalar()

    # A sliding window: calls in this session during the last 60 seconds.
    # The cutoff uses the database's clock (now()) rather than Python's,
    # so it's measured the same way requested_at is stamped.
    # Blocked calls are rows too, so they count: an agent that keeps
    # retrying stays blocked until it actually pauses.
    recent_calls = in_session.filter(ToolCall.requested_at >= func.now() - RATE_WINDOW).scalar()

    return {
        "args": arguments,
        # Facts from the tool registry, so a policy can cover a whole class
        # of tools ("tool.risk_level eq low") instead of naming each one.
        "tool": {"name": tool_name, "risk_level": risk_level},
        "session": {
            # Both counts include the call being decided, so the first
            # call is 1. "gt 10" blocks the 11th call onward.
            "call_count": previous_calls + 1,
            "calls_last_minute": recent_calls + 1,
        },
    }


def evaluate_call(
    db: Session,
    tool_name: str,
    session_id: str,
    arguments: dict[str, Any],
    risk_level: str | None = None,
) -> Decision:
    """Decide one incoming call. Run this BEFORE saving the new row."""
    rules = load_rules(db)
    context = build_context(db, session_id, arguments, tool_name, risk_level)
    return decide(rules, tool_name, context, default=DEFAULT_VERDICT)