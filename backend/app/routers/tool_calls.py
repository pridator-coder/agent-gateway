from fastapi import APIRouter, Depends, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.enforcement import evaluate_call
from app.models import ToolCall
from app.proxy import carry_out
from app.schemas import ToolCallDecision, ToolCallRequest, ToolCallResponse

router = APIRouter(prefix="/v1/tool-calls", tags=["tool-calls"])


@router.post(
    "",
    response_model=ToolCallDecision,
    status_code=status.HTTP_201_CREATED,
)
def request_tool_call(
    payload: ToolCallRequest,
    db: Session = Depends(get_db),
) -> ToolCallDecision:
    # 1. Decide, before the new row exists, so counts don't include this call.
    decision = evaluate_call(db, payload.tool_name, payload.session_id, payload.arguments)

    # 2. Act on the decision: run the tool or not, mask the result if told to.
    outcome = carry_out(decision, payload.tool_name, payload.arguments)

    # 3. Record everything in one row, written once and never updated.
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
    )
    db.add(call)
    db.commit()
    db.refresh(call)

    # 4. The agent gets the outcome, never the internal reason or error detail.
    return ToolCallDecision(
        id=call.id,
        verdict=decision.verdict,
        message=decision.public_reason,
        result=outcome.result,
        error=outcome.public_error,
    )


@router.get("", response_model=list[ToolCallResponse])
def list_tool_calls(session_id: str | None = None, db: Session = Depends(get_db)) -> list[ToolCall]:
    query = db.query(ToolCall)
    if session_id is not None:
        query = query.filter(ToolCall.session_id == session_id)
    return query.order_by(ToolCall.requested_at.desc()).limit(100).all()