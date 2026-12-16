from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ToolCall
from app.schemas import ToolCallRequest, ToolCallResponse
from app.enforcement import evaluate_call
from app.schemas import ToolCallDecision

router = APIRouter(prefix="/v1/tool-calls", tags=["tool-calls"])

@router.post(
    "",
    response_model=ToolCallDecision,
    status_code=status.HTTP_201_CREATED,
)



def request_tool_call(
    payload: ToolCallRequest,
    db: Session = Depends(get_db),

)-> ToolCallDecision:
    decision = evaluate_call(db, payload.tool_name,payload.session_id,payload.arguments)
    call=ToolCall(
        session_id = payload.session_id,
        tool_name = payload.tool_name,
        arguments = payload.arguments,
        verdict=decision.verdict,
        reason = decision.reason,
    )
    db.add(call)
    db.commit()
    db.refresh(call)
    return ToolCallDecision(id=call.id, verdict=decision.verdict, message=decision.public_reason)

@router.get("", response_model=list[ToolCallResponse])
def list_tool_calls(session_id: str | None = None, db: Session = Depends(get_db)) -> list[ToolCall]:
    query = db.query(ToolCall)
    if session_id is not None:
        query = query.filter(ToolCall.session_id == session_id)
    return query.order_by(ToolCall.requested_at.desc()).limit(100).all()