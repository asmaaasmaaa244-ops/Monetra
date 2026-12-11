from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Transaction, User, Wallet
from ..schemas import WalletCreate, WalletOut
from ..security import get_current_user

router = APIRouter(prefix="/api/wallets", tags=["Wallets"])


@router.get("", response_model=list[WalletOut], summary="List user wallets with calculated balances")
def list_wallets(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    wallets = db.query(Wallet).filter(Wallet.user_id == user.id).order_by(Wallet.created_at.asc()).all()
    tx_rows = db.query(Transaction.wallet, Transaction.amount).filter(Transaction.user_id == user.id).all()
    balances: dict[str, float] = {}
    for w_name, amt in tx_rows:
        balances[w_name] = balances.get(w_name, 0.0) + float(amt)
    return [{"id": w.id, "name": w.name, "balance": round(balances.get(w.name, 0.0), 2)} for w in wallets]


@router.post("", response_model=WalletOut, status_code=status.HTTP_201_CREATED, summary="Create a wallet")
def create_wallet(
    payload: WalletCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Wallet name is required.")

    existing = db.query(Wallet).filter(Wallet.user_id == user.id).all()
    if any(w.name.lower() == name.lower() for w in existing):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Wallet already exists.")

    wallet = Wallet(user_id=user.id, name=name)
    db.add(wallet)
    db.commit()
    db.refresh(wallet)
    return {"id": wallet.id, "name": wallet.name, "balance": 0.0}


@router.delete("/{wallet_id}", summary="Delete a wallet and reassign its transactions")
def delete_wallet(
    wallet_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    wallets = db.query(Wallet).filter(Wallet.user_id == user.id).order_by(Wallet.created_at.asc()).all()
    if len(wallets) <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one wallet is required.",
        )

    target = next((w for w in wallets if w.id == wallet_id), None)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Wallet not found.")

    fallback = next(w for w in wallets if w.id != wallet_id)
    (
        db.query(Transaction)
        .filter(Transaction.user_id == user.id, Transaction.wallet == target.name)
        .update({"wallet": fallback.name}, synchronize_session=False)
    )
    db.delete(target)
    db.commit()
    return {"deleted": True, "reassigned_to": fallback.name}
