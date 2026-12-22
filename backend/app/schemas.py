from datetime import datetime
from typing import Any, Literal

# from pydantic import BaseModel, Field
# from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Verdict = Literal["allow", "block", "require_approval", "redact"]

class Usage(BaseModel):
    """Tokens a model used, as reported by the agent."""

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class ToolCallRequest(BaseModel):
    session_id : str = Field(min_length=1,max_length=64)
    tool_name : str = Field(min_length=1,max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)
    usage: Usage | None = None  # the model turn that produced this call

class ApprovalSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Literal["approved", "denied", "expired"]
    reviewer: str | None
    note: str | None
    result: dict[str,Any] | None #An approved call's result lives here
    error: str | None
    tool_ms: float | None
    decided_at: datetime

class ToolCallResponse(BaseModel):
    id: int
    session_id : str
    tool_name: str
    arguments: dict[str,Any]
    verdict: Verdict
    reason: str | None
    requested_at : datetime
    matched_policy_id : int | None
    result: dict[str, Any] | None
    error: str | None
    resolved_at: datetime | None
    approval: ApprovalSummary | None
    request_id: str | None
    decision_ms: float | None
    tool_ms: float | None
    input_tokens: int | None
    output_tokens: int | None

    model_config = {"from_attributes": True}

Operator = Literal["eq", "neq", "gt", "gte", "lt", "lte", "in", "not_in", "matches", "not_matches"]
Action = Literal["allow", "block", "require_approval", "redact"]


class Clause(BaseModel):
    field: str = Field(min_length=1)
    op: Operator
    value: int | float | str | list[str]


class Condition(BaseModel):
    match: Literal["all", "any"] = "all"
    clauses: list[Clause] = []


class PolicyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    tool_name: str = Field(min_length=1)
    condition: Condition
    action: Action
    priority: int
    enabled: bool = True
    public_reason: str = Field(min_length=1, max_length=1024)


class PolicyRead(PolicyCreate):
    model_config = ConfigDict(from_attributes=True)  # build from the ORM row
    id: int


class ToolCallDecision(BaseModel):
    id: int
    verdict: Verdict
    message: str | None
    result: dict[str, Any] | None = None
    error: str | None = None

class ApprovalRequest(BaseModel):
    tool_call_id: int
    decision: Literal["approve", "deny"]
    reviewer: str = Field(min_length=1, max_length=100)
    note: str | None = None


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tool_call_id: int
    status: Literal["approved", "denied", "expired"]
    reviewer: str | None
    note: str | None
    result: dict[str, Any] | None
    error: str | None
    decided_at: datetime

class ToolCallOutcome(BaseModel):
    id: int
    status: Literal["pending", "completed", "refused"]
    message: str | None
    result: dict[str, Any] | None
    error: str | None


class PendingApproval(BaseModel):
    id: int  # the tool call's id: send this as tool_call_id to approve or deny
    session_id: str
    tool_name: str
    arguments: dict[str, Any]
    reason: str | None
    policy_name: str | None
    requested_at: datetime

SessionStatus = Literal["active", "completed", "failed"]


class SessionCreate(BaseModel):
    agent_name: str = Field(min_length=1, max_length=100)
    task: str | None = None


class SessionEnd(BaseModel):
    usage: Usage | None = None  # every model turn in the session, added up
    status: Literal["completed", "failed"]


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_name: str
    task: str | None
    status: SessionStatus
    input_tokens: int  | None
    output_tokens: int | None
    started_at: datetime
    ended_at: datetime | None

class ToolResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    description: str
    args_schema: dict[str, Any]
    risk_level: Literal["low", "medium", "high"]
    enabled: bool

class PolicyHits(BaseModel):
    name: str
    action: Verdict
    hits: int


class HourBucket(BaseModel):
    hour: datetime
    allow: int
    redact: int
    block: int
    require_approval: int


class MetricsResponse(BaseModel):
    hours: int
    include_evals: bool
    total_calls: int
    by_verdict: dict[str, int]
    stopped_rate: float | None  # share of calls blocked or held; None when there were no calls
    decision_ms_p50: float | None
    decision_ms_p95: float | None
    tool_ms_p50: float | None
    tool_ms_p95: float | None
    approvals_approved: int
    approvals_denied: int
    approvals_expired: int
    approval_wait_seconds_p50: float | None
    approvals_pending: int
    input_tokens: int
    output_tokens: int
    sessions_with_tokens: int
    top_policies: list[PolicyHits]
    calls_per_hour: list[HourBucket]