from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Budget, Transaction, User
from ..schemas import BudgetUpsert
from ..security import get_current_user

router = APIRouter(prefix="/api/budgets", tags=["Budgets"])


@router.get("", summary="List monthly budgets with current spending and >=80% alerts")
def list_budgets(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    month_prefix = date.today().isoformat()[:7]
    budgets = db.query(Budget).filter(Budget.user_id == user.id).all()
    month_expenses = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == user.id,
            Transaction.tx_date.like(f"{month_prefix}%"),
            Transaction.amount < 0,
            Transaction.xfer.is_(None),
        )
        .all()
    )

    spent_map: dict[tuple[str, str], float] = {}
    for tx in month_expenses:
        key = (tx.scope or "personal", tx.category)
        spent_map[key] = spent_map.get(key, 0.0) + abs(float(tx.amount))

    items = []
    alerts = []
    budget_dict: dict[str, float] = {}
    for b in budgets:
        spent_amt = round(spent_map.get((b.scope, b.category), 0.0), 2)
        pct = round((spent_amt / b.limit_amount) * 100, 1) if b.limit_amount > 0 else 0.0
        key = f"{b.scope}::{b.category}"
        budget_dict[key] = b.limit_amount
        items.append({
            "key": key,
            "scope": b.scope,
            "category": b.category,
            "limit": b.limit_amount,
            "spent": spent_amt,
            "percent": pct,
        })
        if pct >= 80:
            alerts.append({"scope": b.scope, "category": b.category, "percent": pct})

    return {"budgets": budget_dict, "items": items, "alerts": alerts}


@router.put("", summary="Create or update a category monthly budget limit")
def upsert_budget(
    payload: BudgetUpsert,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    existing = (
        db.query(Budget)
        .filter(
            Budget.user_id == user.id,
            Budget.scope == payload.scope,
            Budget.category == payload.category,
        )
        .first()
    )
    if existing:
        existing.limit_amount = float(payload.limit)
    else:
        existing = Budget(
            user_id=user.id,
            scope=payload.scope,
            category=payload.category,
            limit_amount=float(payload.limit),
        )
        db.add(existing)
    db.commit()
    return {
        "key": f"{existing.scope}::{existing.category}",
        "scope": existing.scope,
        "category": existing.category,
        "limit": existing.limit_amount,
    }


@router.delete("/{scope}/{category}", summary="Delete a monthly budget limit")
def delete_budget(
    scope: str,
    category: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    row = (
        db.query(Budget)
        .filter(Budget.user_id == user.id, Budget.scope == scope, Budget.category == category)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True}
