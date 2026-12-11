from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Goal, User
from ..schemas import GoalContribute, GoalCreate, GoalOut, GoalUpdate
from ..security import get_current_user

router = APIRouter(prefix="/api/goals", tags=["Saving Goals"])


def _serialize_goal(g: Goal) -> dict:
    return {
        "id": g.id,
        "name": g.name,
        "target": g.target,
        "saved": g.saved,
        "scope": g.scope,
    }


@router.get("", response_model=list[GoalOut], summary="List all saving goals")
def list_goals(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.query(Goal).filter(Goal.user_id == user.id).order_by(Goal.created_at.asc()).all()
    return [_serialize_goal(g) for g in rows]


@router.post("", response_model=GoalOut, status_code=status.HTTP_201_CREATED, summary="Create a saving goal")
def create_goal(
    payload: GoalCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    goal = Goal(
        user_id=user.id,
        name=payload.name.strip(),
        target=float(payload.target),
        saved=float(payload.saved),
        scope=payload.scope,
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return _serialize_goal(goal)


@router.put("/{goal_id}", response_model=GoalOut, summary="Update a saving goal")
def update_goal(
    goal_id: str,
    payload: GoalUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    goal = db.query(Goal).filter(Goal.id == goal_id, Goal.user_id == user.id).first()
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found.")
    goal.name = payload.name.strip()
    goal.target = float(payload.target)
    goal.saved = float(payload.saved)
    goal.scope = payload.scope
    db.commit()
    db.refresh(goal)
    return _serialize_goal(goal)


@router.post("/{goal_id}/contribute", response_model=GoalOut, summary="Add savings toward a goal")
def contribute_goal(
    goal_id: str,
    payload: GoalContribute,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    goal = db.query(Goal).filter(Goal.id == goal_id, Goal.user_id == user.id).first()
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found.")
    goal.saved = min(float(goal.target), float(goal.saved) + float(payload.amount))
    db.commit()
    db.refresh(goal)
    return _serialize_goal(goal)


@router.delete("/{goal_id}", summary="Delete a saving goal")
def delete_goal(
    goal_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    goal = db.query(Goal).filter(Goal.id == goal_id, Goal.user_id == user.id).first()
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found.")
    db.delete(goal)
    db.commit()
    return {"deleted": True}
