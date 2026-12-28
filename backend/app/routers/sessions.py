import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import get_agent, get_current_user
from app.database import get_db
from app.events import broadcaster
from app.models import AgentKey, AgentSession
from app.schemas import SessionCreate, SessionEnd, SessionResponse

router = APIRouter(prefix="/v1/sessions", tags=["sessions"])
logger = logging.getLogger("gateway.sessions")


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def start_session(
    payload: SessionCreate,
    agent: AgentKey = Depends(get_agent),
    db: Session = Depends(get_db),
) -> AgentSession:
    """An agent calls this once, before its first tool call."""
    session = AgentSession(
        # The gateway picks the id, so two agents can never collide on one.
        id=f"sess_{uuid.uuid4().hex[:12]}",
        # Who the agent is comes from its key, not from anything it says.
        agent_name=agent.name,
        task=payload.task,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    broadcaster.publish({"type": "session.updated", "id": session.id})
    logger.info("session started", extra={"session_id": session.id, "agent_name": session.agent_name})
    return session


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: str, db: Session = Depends(get_db), _user=Depends(get_current_user)) -> AgentSession:
    session = db.get(AgentSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.post("/{session_id}/end", response_model=SessionResponse)
def end_session(
    session_id: str,
    payload: SessionEnd,
    agent: AgentKey = Depends(get_agent),
    db: Session = Depends(get_db),
) -> AgentSession:
    """An agent calls this once, when its task is done or has failed."""
    session = db.get(AgentSession, session_id, with_for_update=True)
    # Another agent's session gets the same answer as one that doesn't exist,
    # so an agent can't even learn which session ids are real.
    if session is None or session.agent_name != agent.name:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "active":
        raise HTTPException(status_code=409, detail=f"Session already {session.status}")
    session.status = payload.status
    session.ended_at = func.now()
    if payload.usage:
        session.input_tokens = payload.usage.input_tokens
        session.output_tokens = payload.usage.output_tokens
    db.commit()
    db.refresh(session)
    broadcaster.publish({"type": "session.updated", "id": session.id})
    logger.info("session ended", extra={"session_id": session.id, "status": session.status})
    return session