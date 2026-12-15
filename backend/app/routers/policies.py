from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
# plus your get_db, Policy, PolicyCreate, PolicyRead imports
# from fastapi import APIRouter, Depends, status
# from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ToolCall, Policy
from app.schemas import ToolCallRequest, ToolCallResponse, PolicyCreate, PolicyRead
router = APIRouter(prefix="/v1/policies", tags=["policies"])


@router.get("", response_model=list[PolicyRead])
def list_policies(db: Session = Depends(get_db)) -> list[Policy]:
    return db.query(Policy).order_by(Policy.priority).all()


@router.get("/{policy_id}", response_model=PolicyRead)
def get_policy(policy_id: int, db: Session = Depends(get_db)) -> Policy:
    policy = db.get(Policy, policy_id)
    if policy is None:
        raise HTTPException(status_code=404, detail="Policy not found")
    return policy


@router.post("", response_model=PolicyRead, status_code=status.HTTP_201_CREATED)
def create_policy(body: PolicyCreate, db: Session = Depends(get_db)) -> Policy:
    policy = Policy(**body.model_dump())
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


@router.put("/{policy_id}", response_model=PolicyRead)
def update_policy(policy_id: int, body: PolicyCreate, db: Session = Depends(get_db)) -> Policy:
    policy = db.get(Policy, policy_id)
    if policy is None:
        raise HTTPException(status_code=404, detail="Policy not found")
    for field, value in body.model_dump().items():
        setattr(policy, field, value)
    db.commit()
    db.refresh(policy)
    return policy