from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Approval, ToolCall
from app.policy_engine import Decision
from app.proxy import carry_out
from app.schemas import ApprovalRequest, ApprovalResponse

router = APIRouter(prefix="/v1/approvals", tags=["approvals"])


@router.post("", response_model=ApprovalResponse, status_code=status.HTTP_201_CREATED)
def decide_approval(payload: ApprovalRequest, db: Session = Depends(get_db)) -> Approval:
    # 1. Lock the tool call's row. Any other request trying to decide the
    #    same call waits here until this transaction commits or rolls back.
    call = (
        db.query(ToolCall)
        .filter(ToolCall.id == payload.tool_call_id)
        .with_for_update()
        .one_or_none()
    )
    if call is None:
        raise HTTPException(status_code=404, detail="Tool call not found")
    if call.verdict != "require_approval":
        raise HTTPException(status_code=409, detail="This call isn't waiting for approval")

    # 2. With the lock held, check whether someone got here first.
    #    A reviewer who was waiting on the lock lands here and sees the
    #    first reviewer's decision.
    existing = db.query(Approval).filter(Approval.tool_call_id == call.id).one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"Already {existing.status} by {existing.reviewer or 'the system'}")

    # 3. Only now, as the one request allowed through, run the tool.
    if payload.decision == "approve":
        outcome = carry_out(
            Decision(verdict="allow", reason=f"Approved by {payload.reviewer}", public_reason=None),
            call.tool_name,
            call.arguments,
        )
        approval = Approval(
            tool_call_id=call.id,
            status="approved",
            reviewer=payload.reviewer,
            note=payload.note,
            result=outcome.result,
            error=outcome.error,
        )
    else:
        approval = Approval(
            tool_call_id=call.id,
            status="denied",
            reviewer=payload.reviewer,
            note=payload.note,
        )

    # 4. Write the decision. Committing also releases the lock.
    db.add(approval)
    try:
        db.commit()
    except IntegrityError:
        # The unique constraint is the safety net behind the lock: if a
        # second decision ever slipped through, the database refuses it.
        db.rollback()
        raise HTTPException(status_code=409, detail="This call was already decided")
    db.refresh(approval)
    return approval