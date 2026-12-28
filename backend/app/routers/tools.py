from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_user_or_agent
from app.database import get_db
from app.models import Tool
from app.schemas import ToolResponse

router = APIRouter(prefix="/v1/tools", tags=["tools"])


@router.get("", response_model=list[ToolResponse])
def list_tools(db: Session = Depends(get_db), _caller=Depends(get_user_or_agent)) -> list[Tool]:
    """Every tool the gateway offers. The agent reads this at startup to
    learn what it can call and what arguments each tool takes."""
    return db.query(Tool).order_by(Tool.name).all()