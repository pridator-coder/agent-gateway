import logging
import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.auth import get_agent, get_current_user
from app.database import get_db
from app.enforcement import evaluate_call
from app.events import broadcaster
from app.logging_config import request_id_var
from app.models import AgentKey, AgentSession, Approval, Tool, ToolCall
from app.outcomes import describe_outcome
from app.proxy import carry_out
from app.registry import check_call, spec_from_row
from app.schemas import ToolCallDecision, ToolCallOutcome, ToolCallRequest, ToolCallResponse

router = APIRouter(prefix="/v1/tool-calls", tags=["tool-calls"])
logger = logging.getLogger("gateway.tool_calls")


@router.post(
    "",
    response_model=ToolCallDecision,
    status_code=status.HTTP_201_CREATED,
)
def request_tool_call(
    payload: ToolCallRequest,
    agent: AgentKey = Depends(get_agent),
    db: Session = Depends(get_db),
) -> ToolCallDecision:
    # 0. Every call belongs to a session that was started and hasn't ended.
    #    Without this check, an unknown id would hit the foreign key and
    #    come back as a confusing 500 instead of a clear 404.
    session = db.get(AgentSession, payload.session_id)
    # An agent may only add calls to its own sessions. Someone else's session
    # look****actly like one that doesn't exist.
    if session is None or session.agent_name != agent.name:
        raise HTTPException(status_code=404, detail="Unknown session. Start one with POST /v1/sessions.")
    if session.status != "active":
        raise HTTPException(status_code=409, detail=f"Session already {session.status}")

    started = time.perf_counter()

    # 1. Is this a tool we offer, switched on, with valid arguments?
    #    If not, refuse here, before any policy runs.
    tool = db.query(Tool).filter(Tool.name == payload.tool_name).one_or_none()
    refusal = check_call(spec_from_row(tool), payload.tool_name, payload.arguments)

    # 2. Otherwise the policies decide. This runs before the new row exists,
    #    so session counts don't include this call.
    decision = refusal or evaluate_call(
        db, payload.tool_name, payload.session_id, payload.arguments, risk_level=tool.risk_level
    )

    decided = time.perf_counter()

    # 3. Act on the decision: run the tool or not, mask the result if told to.
    outcome = carry_out(decision, payload.tool_name, payload.arguments)
    finished = time.perf_counter()
    tool_ran = decision.verdict in ("allow", "redact")

    # 4. Record everything in one row, written once and never updated.
    call = ToolCall(
        session_id=payload.session_id,
        tool_name=payload.tool_name,
        arguments=payload.arguments,
        verdict=decision.verdict,
        reason=outcome.reason,
        matched_policy_id=decision.policy_id,
        result=outcome.result,
        error=outcome.error,
        resolved_at=func.now() if outcome.resolved else None,
        request_id=request_id_var.get(),
        decision_ms=round((decided - started) * 1000, 2),
        tool_ms=round((finished - decided) * 1000, 2) if tool_ran else None,
        input_tokens=payload.usage.input_tokens if payload.usage else None,
        output_tokens=payload.usage.output_tokens if payload.usage else None,
    )
    db.add(call)
    db.commit()
    db.refresh(call)
    # Only after the commit: a dashboard that re-fetches must find the row.
    broadcaster.publish({"type": "tool_call.created", "id": call.id})
    logger.info(
        "tool call decided",
        extra={
            "tool_call_id": call.id,
            "session_id": call.session_id,
            "tool": call.tool_name,
            "verdict": call.verdict,
            "policy_id": call.matched_policy_id,
            "tool_error": call.error,
            "decision_ms": call.decision_ms,
            "tool_ms": call.tool_ms,
        },
    )

    # 5. The agent gets the outcome, never the internal reason or error detail.
    return ToolCallDecision(
        id=call.id,
        verdict=decision.verdict,
        message=decision.public_reason,
        result=outcome.result,
        error=outcome.public_error,
    )


@router.get("", response_model=list[ToolCallResponse])
def list_tool_calls(
    session_id: str | None = None,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
) -> list[ToolCall]:
    # selectinload fetches every listed call's approval in one extra query,
    # instead of one query per call (the "N+1" problem).
    query = db.query(ToolCall).options(selectinload(ToolCall.approval))
    if session_id is not None:
        query = query.filter(ToolCall.session_id == session_id)
    return query.order_by(ToolCall.requested_at.desc()).limit(100).all()


@router.get("/{tool_call_id}/outcome", response_model=ToolCallOutcome)
def get_outcome(
    tool_call_id: int,
    agent: AgentKey = Depends(get_agent),
    db: Session = Depends(get_db),
) -> ToolCallOutcome:
    """The endpoint the agent polls while a held call waits for a reviewer."""
    call = db.get(ToolCall, tool_call_id)
    session = db.get(AgentSession, call.session_id) if call else None
    if call is None or session is None or session.agent_name != agent.name:
        raise HTTPException(status_code=404, detail="Tool call not found")
    approval = db.query(Approval).filter(Approval.tool_call_id == call.id).one_or_none()

    view = describe_outcome(call, approval)
    return ToolCallOutcome(
        id=call.id,
        status=view.status,
        message=view.message,
        result=view.result,
        error=view.error,
    )