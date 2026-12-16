"""Enforcement: the database work around the pure policy engine.

policy_engine.py decides; this file fetches what it needs to decide.
It loads the policies, gathers facts about the session, and hands
plain values to decide(). Keeping the two apart is why the engine's
tests never need a database.
"""
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Policy, ToolCall
from app.policy_engine import Action, Decision, Rule, decide

# What happens when no policy matches: "allow" is a denylist (everything
# is permitted unless a policy catches it), "block" is an allowlist.
DEFAULT_VERDICT: Action = "allow"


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


def build_context(db: Session, session_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Everything a condition can refer to: args.* and session.*"""
    previous_calls = (
        db.query(func.count(ToolCall.id)).filter(ToolCall.session_id == session_id).scalar()
    )
    return {
        "args": arguments,
        # This call's number within its session: the first call is 1.
        # A policy "session.call_count gt 20" blocks the 21st call onward.
        "session": {"call_count": previous_calls + 1},
    }


def evaluate_call(db: Session, tool_name: str, session_id: str, arguments: dict[str, Any]) -> Decision:
    """Decide one incoming call. Run this BEFORE saving the new row."""
    rules = load_rules(db)
    context = build_context(db, session_id, arguments)
    return decide(rules, tool_name, context, default=DEFAULT_VERDICT)