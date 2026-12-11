from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Goal, Transaction, User
from ..security import get_current_user

router = APIRouter(prefix="/api/reports", tags=["Reports & Insights"])


def _shift_month(year: int, month: int, offset: int) -> str:
    total_months = year * 12 + (month - 1) + offset
    new_year, new_month_idx = divmod(total_months, 12)
    return f"{new_year:04d}-{new_month_idx + 1:02d}"


@router.get("/summary", summary="Get monthly financial summary, category breakdown, and cash flow")
def report_summary(
    scope: str = Query(default="all", pattern="^(all|personal|business)$"),
    period_offset: int = Query(default=0, ge=-12, le=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    today_d = date.today()
    target_month = _shift_month(today_d.year, today_d.month, period_offset)
    prev_month = _shift_month(today_d.year, today_d.month, period_offset - 1)

    all_tx = db.query(Transaction).filter(Transaction.user_id == user.id).all()
    scoped = [
        t for t in all_tx
        if scope == "all" or (t.scope or "personal") == scope
    ]

    cur_tx = [t for t in scoped if t.tx_date.startswith(target_month)]
    prev_tx = [t for t in scoped if t.tx_date.startswith(prev_month)]

    income = sum(t.amount for t in cur_tx if not t.xfer and t.amount > 0)
    expenses = sum(abs(t.amount) for t in cur_tx if not t.xfer and t.amount < 0)
    prev_income = sum(t.amount for t in prev_tx if not t.xfer and t.amount > 0)
    prev_expenses = sum(abs(t.amount) for t in prev_tx if not t.xfer and t.amount < 0)
    total_balance = sum(t.amount for t in scoped if t.tx_date[:7] <= target_month)

    by_category: dict[str, float] = {}
    for t in cur_tx:
        if not t.xfer and t.amount < 0:
            by_category[t.category] = round(by_category.get(t.category, 0.0) + abs(t.amount), 2)

    highest_category = max(by_category.items(), key=lambda kv: kv[1])[0] if by_category else None

    cash_flow_months = [_shift_month(today_d.year, today_d.month, i - 6) for i in range(7)]
    cash_flow = []
    for m in cash_flow_months:
        m_tx = [t for t in scoped if t.tx_date.startswith(m) and not t.xfer]
        cash_flow.append({
            "month": m,
            "income": round(sum(t.amount for t in m_tx if t.amount > 0), 2),
            "expenses": round(sum(abs(t.amount) for t in m_tx if t.amount < 0), 2),
        })

    goals = db.query(Goal).filter(Goal.user_id == user.id).all()
    total_saved = sum(g.saved for g in goals)
    total_target = sum(g.target for g in goals)

    return {
        "month": target_month,
        "scope": scope,
        "total_balance": round(total_balance, 2),
        "income": round(income, 2),
        "expenses": round(expenses, 2),
        "net_cash_flow": round(income - expenses, 2),
        "prev_income": round(prev_income, 2),
        "prev_expenses": round(prev_expenses, 2),
        "highest_category": highest_category,
        "spending_by_category": by_category,
        "cash_flow": cash_flow,
        "goals_saved": round(total_saved, 2),
        "goals_target": round(total_target, 2),
    }
