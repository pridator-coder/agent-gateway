from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import Policy, Tool
from app.schemas import PolicyCreate, PolicyRead

router = APIRouter(prefix="/v1/policies", tags=["policies"])


def _require_known_tool(db: Session, tool_name: str) -> None:
    """A policy for a tool that doesn't exist would never fire, and nothing
    would say so. A typo like "refund_paymnet" must fail loudly here."""
    if tool_name == "*":
        return
    if db.query(Tool).filter(Tool.name == tool_name).one_or_none() is None:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown tool '{tool_name}'. Use a tool from GET /v1/tools, or * for every tool.",
        )


@router.get("", response_model=list[PolicyRead])
def list_policies(db: Session = Depends(get_db), _user=Depends(get_current_user)) -> list[Policy]:
    return db.query(Policy).order_by(Policy.priority).all()


@router.get("/{policy_id}", response_model=PolicyRead)
def get_policy(policy_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)) -> Policy:
    policy = db.get(Policy, policy_id)
    if policy is None:
        raise HTTPException(status_code=404, detail="Policy not found")
    return policy


@router.post("", response_model=PolicyRead, status_code=status.HTTP_201_CREATED)
def create_policy(
    body: PolicyCreate,
    db: Session = Depends(get_db),
    _operator=Depends(require_role("operator")),
) -> Policy:
    _require_known_tool(db, body.tool_name)
    policy = Policy(**body.model_dump())
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


@router.put("/{policy_id}", response_model=PolicyRead)
def update_policy(
    policy_id: int,
    body: PolicyCreate,
    db: Session = Depends(get_db),
    _operator=Depends(require_role("operator")),
) -> Policy:
    policy = db.get(Policy, policy_id)
    if policy is None:
        raise HTTPException(status_code=404, detail="Policy not found")
    _require_known_tool(db, body.tool_name)
    for field, value in body.model_dump().items():
        setattr(policy, field, value)
    db.commit()
    db.refresh(policy)
    return policy