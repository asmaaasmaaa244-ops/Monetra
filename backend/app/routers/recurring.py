from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import RecurringTransaction, Transaction, User, Wallet
from ..schemas import RecurringCreate, RecurringOut
from ..security import get_current_user
from ..services.finance import advance_recurring_date, auto_categorize, serialize_tx

router = APIRouter(prefix="/api/recurring", tags=["Recurring Transactions"])


def _serialize_rec(r: RecurringTransaction) -> dict:
    return {
        "id": r.id,
        "t": r.title,
        "amt": r.amount,
        "cat": r.category,
        "frequency": r.frequency,
        "next": r.next_date,
        "day": r.day_of_month,
        "wallet": r.wallet,
        "scope": r.scope,
    }


@router.get("", response_model=list[RecurringOut], summary="List recurring transaction rules")
def list_recurring(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = (
        db.query(RecurringTransaction)
        .filter(RecurringTransaction.user_id == user.id)
        .order_by(RecurringTransaction.next_date.asc())
        .all()
    )
    return [_serialize_rec(r) for r in rows]


@router.post(
    "",
    response_model=RecurringOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new recurring transaction rule",
)
def create_recurring(
    payload: RecurringCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    title = payload.t.strip()
    cat = (payload.cat or "").strip() or auto_categorize(title, "expense")
    default_wallet = payload.wallet
    if not default_wallet:
        bank_wallet = (
            db.query(Wallet)
            .filter(Wallet.user_id == user.id, Wallet.name == "Bank")
            .first()
        )
        any_wallet = db.query(Wallet).filter(Wallet.user_id == user.id).first()
        default_wallet = bank_wallet.name if bank_wallet else (any_wallet.name if any_wallet else "Cash")

    start_d = date.fromisoformat(payload.next)
    rec = RecurringTransaction(
        user_id=user.id,
        title=title,
        amount=-abs(float(payload.amount)),
        category=cat,
        frequency=payload.frequency,
        next_date=payload.next,
        day_of_month=start_d.day if payload.frequency == "monthly" else None,
        wallet=default_wallet,
        scope=payload.scope,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _serialize_rec(rec)


@router.delete("/{rec_id}", summary="Delete a recurring transaction rule")
def delete_recurring(
    rec_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rec = (
        db.query(RecurringTransaction)
        .filter(RecurringTransaction.id == rec_id, RecurringTransaction.user_id == user.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recurring rule not found.")
    db.delete(rec)
    db.commit()
    return {"deleted": True}


@router.post("/run-due", summary="Generate transactions for all due recurring rules")
def run_due_recurring(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    now_iso = date.today().isoformat()
    rules = (
        db.query(RecurringTransaction)
        .filter(RecurringTransaction.user_id == user.id)
        .all()
    )

    added: list[Transaction] = []
    for rule in rules:
        loops = 0
        while rule.next_date <= now_iso and loops < 36:
            loops += 1
            tx = Transaction(
                user_id=user.id,
                title=rule.title,
                amount=rule.amount,
                category=rule.category,
                tx_date=rule.next_date,
                wallet=rule.wallet or "Bank",
                scope=rule.scope or "personal",
            )
            db.add(tx)
            added.append(tx)
            next_iso, day_val = advance_recurring_date(
                rule.next_date, rule.frequency, rule.day_of_month
            )
            rule.next_date = next_iso
            rule.day_of_month = day_val

    db.commit()
    for tx in added:
        db.refresh(tx)

    return {
        "added_count": len(added),
        "added_transactions": [serialize_tx(tx) for tx in added],
        "recurring": [_serialize_rec(r) for r in rules],
    }
