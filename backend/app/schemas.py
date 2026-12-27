import json
import re
from datetime import datetime
from typing import Any, Literal

# from pydantic import BaseModel, Field
# from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Verdict = Literal["allow", "block", "require_approval", "redact"]

class Usage(BaseModel):
    """Tokens a model used, as reported by the agent."""

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


MAX_ARGUMENTS_BYTES = 16_384


class ToolCallRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    tool_name: str = Field(min_length=1, max_length=100)
    arguments: dict[str, Any]
    usage: Usage | None = None  # the model turn that produced this call

    @field_validator("arguments")
    @classmethod
    def arguments_must_be_small(cls, arguments: dict[str, Any]) -> dict[str, Any]:
        # Every call is stored, matched against patterns and logged in part,
        # so an enormous payload costs the gateway everywhere at once.
        size = len(json.dumps(arguments, ensure_ascii=False).encode())
        if size > MAX_ARGUMENTS_BYTES:
            raise ValueError(f"arguments are {size} bytes; the limit is {MAX_ARGUMENTS_BYTES}")
        return arguments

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
Action = Verdict


# The facts a condition can use besides args.*. Keep in step with
# build_context in enforcement.py: a field that isn't listed there never
# exists, so a policy using it would silently never fire.
KNOWN_FIELDS = {"session.call_count", "session.calls_last_minute", "tool.name", "tool.risk_level"}
_ARGS_FIELD = re.compile(r"args(\.[A-Za-z0-9_]+)+")
NUMERIC_OPS = {"gt", "gte", "lt", "lte"}
LIST_OPS = {"in", "not_in"}
PATTERN_OPS = {"matches", "not_matches"}
# Long, convoluted patterns are where catastrophic backtracking (ReDoS) hides.
MAX_PATTERN_LENGTH = 200


class Clause(BaseModel):
    field: str = Field(min_length=1, max_length=100)
    op: Operator
    # bool is listed first so true/false stay booleans. Otherwise Pydantic
    # would quietly turn true into 1, and "gt true" would look like "gt 1".
    value: bool | int | float | str | list[str]

    @field_validator("field")
    @classmethod
    def field_must_exist(cls, field: str) -> str:
        if field in KNOWN_FIELDS or _ARGS_FIELD.fullmatch(field):
            return field
        raise ValueError(f"unknown field '{field}': use args.<argument> or one of {', '.join(sorted(KNOWN_FIELDS))}")

    @model_validator(mode="after")
    def value_must_suit_operator(self) -> "Clause":
        value = self.value
        if self.op in NUMERIC_OPS and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise ValueError(f"'{self.op}' compares numbers, so its value must be a number")
        if self.op in LIST_OPS and not (isinstance(value, list) and value):
            raise ValueError(f"'{self.op}' needs a non-empty list of values")
        if self.op in ("eq", "neq") and isinstance(value, list):
            raise ValueError(f"'{self.op}' compares one value; use 'in' or 'not_in' for a list")
        if self.op in PATTERN_OPS:
            if not isinstance(value, str):
                raise ValueError(f"'{self.op}' needs a pattern as text")
            if len(value) > MAX_PATTERN_LENGTH:
                raise ValueError(f"patterns are limited to {MAX_PATTERN_LENGTH} characters")
            try:
                re.compile(value)
            except re.error as exc:
                raise ValueError(f"invalid pattern: {exc}") from exc
        return self


class Condition(BaseModel):
    match: Literal["all", "any"] = "all"
    clauses: list[Clause] = Field(default_factory=list, max_length=20)


class PolicyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    # "*" or a tool name. Whether that tool exists is checked in the router,
    # which can see the tools table.
    tool_name: str = Field(pattern=r"^(\*|[a-z][a-z0-9_]{0,99})$")
    condition: Condition
    action: Action
    priority: int = Field(ge=0, le=10_000)
    enabled: bool = True
    public_reason: str | None = Field(default=None, max_length=500)


# Reading is deliberately lenient. The strict rules above apply to what's
# written from now on; a policy saved before a rule existed must still be
# readable, or one old row would break the whole policy list with a 500.
class StoredClause(BaseModel):
    field: str
    op: str
    value: Any


class StoredCondition(BaseModel):
    match: str = "all"
    clauses: list[StoredClause] = []


class PolicyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    tool_name: str
    condition: StoredCondition
    action: str
    priority: int
    enabled: bool
    public_reason: str | None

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
    note: str | None = Field(default=None, max_length=1000)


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
    task: str | None = Field(default=None, max_length=2000)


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