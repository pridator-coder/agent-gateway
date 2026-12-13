from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

class ToolCallRequest(BaseModel):
    session_id : str = Field(min_length=1,max_length=64)
    tool_name : str = Field(min_length=1,max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolCallResponse(BaseModel):
    id: int
    session_id : str
    tool_name: str
    arguments: dict[str,Any]
    verdict: Literal["allowed", "blocked", "pending_approval"]
    reason: str | None
    requested_at : datetime

    model_config = {"from_attributes": True}
    
