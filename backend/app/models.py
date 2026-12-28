from datetime import UTC, datetime
from typing import Any


from sqlalchemy import DateTime, Integer, String, ForeignKey, Text, CheckConstraint, func, true, Float
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)

class AgentSession(Base):
    """One run of an agent on one task. Named AgentSession, not Session,
    because Session already means SQLAlchemy's database session."""

    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'completed', 'failed')", name="ck_sessions_status"),
    )

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    agent_name: Mapped[str] = mapped_column(String(100))
    task: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), server_default="active")
    user_id: Mapped[str | None] = mapped_column(String(100))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
        # Reported by the agent when it ends the session: every model turn's
    # tokens, including the final answer, which made no tool call.
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)


class ToolCall(Base):
    __tablename__ = "tool_calls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    session_id: Mapped[str] = mapped_column(
        String(100), ForeignKey("sessions.id", name="fk_tool_calls_session_id"), index=True
    )
    tool_name: Mapped[str] = mapped_column(String(128), nullable=False)
    arguments: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(512), nullable=True)

    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    
    matched_policy_id: Mapped[int | None] = mapped_column(
        ForeignKey("policies.id", ondelete="SET NULL", name="fk_tool_calls_matched_policy_id")
    )
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
     # The X-Request-ID of the call, to find its log lines.
    request_id: Mapped[str | None] = mapped_column(String(64), index=True)
    # How long the gateway spent deciding (registry check and policies),
    # and running the tool. tool_ms is empty when the tool didn't run.
    decision_ms: Mapped[float | None] = mapped_column(Float)
    tool_ms: Mapped[float | None] = mapped_column(Float)
    # The tokens of the model turn that produced this call, as reported by
    # the agent. Empty for the scripted model, which reports none.
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    # The decision on this call, if it was held and someone (or the timeout)
    # decided. Not a column: SQLAlchemy finds it through approvals.tool_call_id.
    approval: Mapped["Approval | None"] = relationship()




class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    tool_name: Mapped[str] = mapped_column(String(100))
    condition: Mapped[dict] = mapped_column(JSONB)
    action: Mapped[str] = mapped_column(String(32))
    priority: Mapped[int] = mapped_column(Integer)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    public_reason: Mapped[str] = mapped_column(String(1024))

class Approval(Base):
    """A reviewer's (or the timeout's) final decision on a held call.

    At most one row per tool call, written once. The unique constraint
    on tool_call_id is what makes simultaneous decisions safe.
    """

    __tablename__ = "approvals"
    __table_args__ = (
        CheckConstraint("status IN ('approved', 'denied', 'expired')", name="ck_approvals_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tool_call_id: Mapped[int] = mapped_column(ForeignKey("tool_calls.id"), unique=True)
    status: Mapped[str] = mapped_column(String(16))
    reviewer: Mapped[str | None] = mapped_column(String(100))
    note: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    tool_ms: Mapped[float | None] = mapped_column(Float)  # an approved call runs at decision time
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class Tool(Base):
    """What a tool is: its description, argument schema and risk.
    What it does lives in app/tools.py."""

    __tablename__ = "tools"
    __table_args__ = (
        CheckConstraint("risk_level IN ('low', 'medium', 'high')", name="ck_tools_risk_level"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(Text)
    args_schema: Mapped[dict[str, Any]] = mapped_column(JSONB)
    risk_level: Mapped[str] = mapped_column(String(16))
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=true())

class User(Base):
    """A person who uses the dashboard: an operator (edits policies) or a
    reviewer (approves and denies held calls)."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('operator', 'reviewer')", name="ck_users_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    # Never the password itself: an Argon2 hash, which can check a password
    # but can't be turned back into one.
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16))
    active: Mapped[bool] = mapped_column(Boolean, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AgentKey(Base):
    """An API key an agent presents in the X-API-Key header. The key names
    the agent, so a session's agent_name can't be made up by the caller."""

    __tablename__ = "agent_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    # SHA-256 of the key. The key itself is shown once, when created.
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    prefix: Mapped[str] = mapped_column(String(16))  # the first few characters, to tell keys apart
    active: Mapped[bool] = mapped_column(Boolean, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())