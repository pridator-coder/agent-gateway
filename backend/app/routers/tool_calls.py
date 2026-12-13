from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ToolCall
from app.schemas import ToolCallRequest, ToolCallResponse

router = APIRouter(prefix="/v1/tool-calls", tags=["tool-calls"])

@router.post(
    "",
    response_model=ToolCallResponse,
    status_code=status.HTTP_201_CREATED,
)



def request_tool_call(
    payload: ToolCallRequest,
    db: Session = Depends(get_db),

)-> ToolCall:
    call=ToolCall(
        session_id = payload.session_id,
        tool_name = payload.tool_name,
        arguments = payload.arguments,
        verdict="allowed",
        reason = "No policy engine yet",
    )
    db.add(call)
    db.commit()
    db.refresh(call)
    return call

@router.get("", response_model=list[ToolCallResponse])
def list_tool_calls(db: Session = Depends(get_db)) -> list[ToolCall]:
    return db.query(ToolCall).order_by(ToolCall.requested_at.desc()).limit(100).all()