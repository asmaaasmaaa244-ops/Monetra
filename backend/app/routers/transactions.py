from __future__ import annotations

import csv
import io
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Transaction, User
from ..schemas import (
    OwnerTransferCreate,
    TransactionCreate,
    TransactionCreateResponse,
    TransactionOut,
    TransactionUpdate,
)
from ..security import get_current_user
from ..services.finance import auto_categorize, serialize_tx

router = APIRouter(prefix="/api/transactions", tags=["Transactions"])


def _apply_filters(query, q: str | None, tx_type: str | None, cat: str | None, scope: str | None, date_from: str | None, date_to: str | None):
    if tx_type == "transfer":
        query = query.filter(Transaction.xfer.isnot(None))
    elif tx_type == "income":
        query = query.filter(Transaction.xfer.is_(None), Transaction.amount > 0)
    elif tx_type == "expense":
        query = query.filter(Transaction.xfer.is_(None), Transaction.amount < 0)

    if cat:
        query = query.filter(Transaction.category == cat)
    if scope in ("personal", "business"):
        query = query.filter(Transaction.scope == scope)
    if date_from:
        query = query.filter(Transaction.tx_date >= date_from)
    if date_to:
        query = query.filter(Transaction.tx_date <= date_to)

    rows = query.order_by(Transaction.tx_date.desc(), Transaction.created_at.desc()).all()
    if q:
        needle = q.strip().lower()
        rows = [
            r for r in rows
            if needle in f"{r.title} {r.category} {r.wallet}".lower()
        ]
    return rows


@router.get("", response_model=list[TransactionOut], summary="List and filter user transactions")
def list_transactions(
    q: str | None = Query(default=None, description="Search title, category, or wallet"),
    type: str | None = Query(default=None, description="Filter by expense, income, or transfer"),
    category: str | None = Query(default=None),
    scope: str | None = Query(default=None, description="personal or business"),
    date_from: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    date_to: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    base_query = db.query(Transaction).filter(Transaction.user_id == user.id)
    rows = _apply_filters(base_query, q, type, category, scope, date_from, date_to)
    return [serialize_tx(r) for r in rows]


@router.post(
    "",
    response_model=TransactionCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an income or expense transaction",
)
def create_transaction(
    payload: TransactionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    title = payload.t.strip()
    cat = (payload.cat or "").strip() or auto_categorize(title, payload.kind)
    signed_amount = float(payload.amount) if payload.kind == "income" else -float(payload.amount)

    smart_alert: str | None = None
    if signed_amount < 0:
        prev_expenses = (
            db.query(Transaction.amount)
            .filter(Transaction.user_id == user.id, Transaction.amount < 0, Transaction.xfer.is_(None))
            .all()
        )
        if prev_expenses:
            avg_exp = sum(abs(row[0]) for row in prev_expenses) / len(prev_expenses)
            if avg_exp > 0 and abs(signed_amount) > avg_exp * 3:
                smart_alert = (
                    "تنبيه: المصروف ده أعلى بكتير من متوسط مصروفاتك."
                    if user.lang == "ar"
                    else "Smart alert: this expense is much higher than your average spending."
                )

    tx = Transaction(
        user_id=user.id,
        title=title,
        amount=signed_amount,
        category=cat,
        tx_date=payload.d,
        wallet=payload.wallet.strip() or "Cash",
        scope=payload.scope,
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return {"transaction": serialize_tx(tx), "smart_alert": smart_alert}


@router.post(
    "/transfer",
    response_model=list[TransactionOut],
    status_code=status.HTTP_201_CREATED,
    summary="Create a paired owner transfer between Personal and Business accounts",
)
def create_owner_transfer(
    payload: OwnerTransferCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    pair_id = f"pair_{uuid4().hex[:12]}"
    from_scope = "business" if payload.direction == "draw" else "personal"
    to_scope = "personal" if payload.direction == "draw" else "business"
    title = payload.t.strip()
    amt = float(payload.amount)

    inflow = Transaction(
        user_id=user.id,
        title=title,
        amount=amt,
        category="Transfer",
        tx_date=payload.d,
        wallet=payload.to_wallet.strip() or "Cash",
        scope=to_scope,
        xfer=payload.direction,
        pair=pair_id,
    )
    outflow = Transaction(
        user_id=user.id,
        title=title,
        amount=-amt,
        category="Transfer",
        tx_date=payload.d,
        wallet=payload.from_wallet.strip() or "Bank",
        scope=from_scope,
        xfer=payload.direction,
        pair=pair_id,
    )
    db.add_all([inflow, outflow])
    db.commit()
    db.refresh(inflow)
    db.refresh(outflow)
    return [serialize_tx(inflow), serialize_tx(outflow)]


@router.put("/{tx_id}", response_model=TransactionOut, summary="Update an existing transaction")
def update_transaction(
    tx_id: str,
    payload: TransactionUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    tx = db.query(Transaction).filter(Transaction.id == tx_id, Transaction.user_id == user.id).first()
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")
    if tx.xfer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Owner transfers cannot be edited directly; delete and recreate instead.",
        )

    title = payload.t.strip()
    tx.title = title
    tx.amount = float(payload.amount) if payload.kind == "income" else -float(payload.amount)
    tx.category = (payload.cat or "").strip() or auto_categorize(title, payload.kind)
    tx.tx_date = payload.d
    tx.wallet = payload.wallet.strip() or "Cash"
    tx.scope = payload.scope
    db.commit()
    db.refresh(tx)
    return serialize_tx(tx)


@router.delete("/{tx_id}", summary="Delete a transaction (or both legs of a paired transfer)")
def delete_transaction(
    tx_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    tx = db.query(Transaction).filter(Transaction.id == tx_id, Transaction.user_id == user.id).first()
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")

    if tx.pair:
        deleted = (
            db.query(Transaction)
            .filter(Transaction.user_id == user.id, Transaction.pair == tx.pair)
            .delete(synchronize_session=False)
        )
    else:
        db.delete(tx)
        deleted = 1

    db.commit()
    return {"deleted": deleted}


def _safe_csv_cell(val: object) -> str:
    s = str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


@router.get("/export/csv", summary="Export filtered transactions as UTF-8 CSV")
def export_transactions_csv(
    scope: str | None = Query(default=None),
    month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    query = db.query(Transaction).filter(Transaction.user_id == user.id)
    if scope in ("personal", "business"):
        query = query.filter(Transaction.scope == scope)
    if month:
        query = query.filter(Transaction.tx_date.like(f"{month}%"))

    rows = query.order_by(Transaction.tx_date.desc()).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Description", "Amount", "Type", "Category", "Date", "Wallet", "Account"])
    for r in rows:
        kind_label = "Owner transfer" if r.xfer else ("Expense" if r.amount < 0 else "Income")
        writer.writerow([
            _safe_csv_cell(r.title),
            abs(r.amount),
            kind_label,
            _safe_csv_cell(r.category),
            r.tx_date,
            _safe_csv_cell(r.wallet),
            r.scope,
        ])

    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="monetra-transactions.csv"'},
    )
