import logging
import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_role
from app.database import get_db
from app.events import broadcaster
from app.models import Approval, Policy, ToolCall, User
from app.policy_engine import Decision
from app.proxy import carry_out
from app.schemas import ApprovalRequest, ApprovalResponse, PendingApproval

router = APIRouter(prefix="/v1/approvals", tags=["approvals"])
logger = logging.getLogger("gateway.approvals")


@router.get("/pending", response_model=list[PendingApproval])
def list_pending(db: Session = Depends(get_db), _user=Depends(get_current_user)) -> list[PendingApproval]:
    """Held calls nobody has decided yet, oldest first, with what a reviewer needs."""
    rows = (
        db.query(ToolCall, Policy.name)
        # LEFT JOIN approvals, then keep rows where no approval matched:
        # "held calls that have no decision yet".
        .outerjoin(Approval, Approval.tool_call_id == ToolCall.id)
        # Also bring in the name of the policy that held the call.
        # Outer join, because older rows have no matched_policy_id.
        .outerjoin(Policy, Policy.id == ToolCall.matched_policy_id)
        .filter(ToolCall.verdict == "require_approval", Approval.id.is_(None))
        # Oldest first: a queue is served in the order requests arrived.
        .order_by(ToolCall.requested_at.asc())
        .all()
    )
    return [
        PendingApproval(
            id=call.id,
            session_id=call.session_id,
            tool_name=call.tool_name,
            arguments=call.arguments,
            reason=call.reason,
            policy_name=policy_name,
            requested_at=call.requested_at,
        )
        for call, policy_name in rows
    ]


@router.post("", response_model=ApprovalResponse, status_code=status.HTTP_201_CREATED)
def decide_approval(
    payload: ApprovalRequest,
    reviewer: User = Depends(require_role("reviewer")),
    db: Session = Depends(get_db),
) -> Approval:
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
        logger.info(
            "approval refused: already decided",
            extra={"tool_call_id": call.id, "reviewer": reviewer.username, "existing_status": existing.status},
        )
        raise HTTPException(status_code=409, detail=f"Already {existing.status} by {existing.reviewer or 'the system'}")

    # 3. Only now, as the one request allowed through, run the tool.
    if payload.decision == "approve":
        started = time.perf_counter()
        outcome = carry_out(
            Decision(verdict="allow", reason=f"Approved by {reviewer.username}", public_reason=None),
            call.tool_name,
            call.arguments,
        )
        approval = Approval(
            tool_call_id=call.id,
            status="approved",
            reviewer=reviewer.username,
            note=payload.note,
            result=outcome.result,
            error=outcome.error,
            tool_ms=round((time.perf_counter() - started) * 1000, 2),
        )
    else:
        approval = Approval(
            tool_call_id=call.id,
            status="denied",
            reviewer=reviewer.username,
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
    broadcaster.publish({"type": "approval.decided", "tool_call_id": call.id, "status": approval.status})
    logger.info(
        "approval decided",
        extra={
            "tool_call_id": call.id,
            "session_id": call.session_id,
            "status": approval.status,
            "reviewer": approval.reviewer,
            "tool_error": approval.error,
        },
    )
    return approval