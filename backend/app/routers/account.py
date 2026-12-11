from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Budget, Goal, RecurringTransaction, Transaction, User, Wallet
from ..schemas import VALID_PROFILES, PreferencesUpdateRequest, ProfileUpdateRequest
from ..security import get_current_user
from ..services.finance import (
    compute_plan,
    ensure_default_wallets,
    seed_demo_data,
    serialize_tx,
    serialize_user,
)

router = APIRouter(prefix="/api", tags=["Account & Bootstrap"])


def build_bootstrap_payload(db: Session, user: User) -> dict:
    ensure_default_wallets(db, user.id)
    db.commit()

    tx_rows = (
        db.query(Transaction)
        .filter(Transaction.user_id == user.id)
        .order_by(Transaction.tx_date.desc(), Transaction.created_at.desc())
        .all()
    )
    budget_rows = db.query(Budget).filter(Budget.user_id == user.id).all()
    goal_rows = (
        db.query(Goal)
        .filter(Goal.user_id == user.id)
        .order_by(Goal.created_at.asc())
        .all()
    )
    wallet_rows = (
        db.query(Wallet)
        .filter(Wallet.user_id == user.id)
        .order_by(Wallet.created_at.asc())
        .all()
    )
    rec_rows = (
        db.query(RecurringTransaction)
        .filter(RecurringTransaction.user_id == user.id)
        .order_by(RecurringTransaction.next_date.asc())
        .all()
    )

    wallet_balances: dict[str, float] = {w.name: 0.0 for w in wallet_rows}
    for t in tx_rows:
        wallet_balances[t.wallet] = wallet_balances.get(t.wallet, 0.0) + float(t.amount)

    u = serialize_user(user)
    return {
        "user": u,
        "tx": [serialize_tx(t) for t in tx_rows],
        "budgets": {f"{b.scope}::{b.category}": b.limit_amount for b in budget_rows},
        "goals": [
            {"id": g.id, "name": g.name, "target": g.target, "saved": g.saved, "scope": g.scope}
            for g in goal_rows
        ],
        "wallets": [
            {"id": w.id, "name": w.name, "balance": round(wallet_balances.get(w.name, 0.0), 2)}
            for w in wallet_rows
        ],
        "recurring": [
            {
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
            for r in rec_rows
        ],
        "types": u["types"],
        "type": u["type"],
        "activeTool": u["activeTool"],
        "plan": u["plan"],
        "settings": {"currency": u["currency"]},
        "bankConnected": u["bankConnected"],
        "subscription": u["subscription"],
    }


@router.get("/bootstrap", summary="Load full hydrated workspace state for the authenticated user")
def get_bootstrap(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return build_bootstrap_payload(db, user)


@router.put("/profile", summary="Update user profile types, plan, currency, or display name")
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if payload.name is not None:
        cleaned = payload.name.strip()
        if len(cleaned) < 2:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Name too short.")
        user.name = cleaned

    if payload.types is not None:
        valid_types = [t for t in payload.types if t in VALID_PROFILES]
        if not valid_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one valid profile type is required.",
            )
        user.types_json = json.dumps(valid_types)
        user.active_type = valid_types[0]
        if not payload.activeTool and user.active_tool not in valid_types:
            user.active_tool = valid_types[0]
        if payload.plan is None:
            user.plan_json = json.dumps(compute_plan(valid_types))

    if payload.activeTool is not None:
        user.active_tool = payload.activeTool

    if payload.plan is not None:
        if len(payload.plan) != 3 or sum(payload.plan) <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Plan must contain 3 positive split percentages.",
            )
        user.plan_json = json.dumps(payload.plan)

    if payload.currency is not None:
        user.currency = payload.currency.strip().upper()

    db.commit()
    db.refresh(user)
    return serialize_user(user)


@router.put("/preferences", summary="Update UI theme and language preferences")
def update_preferences(
    payload: PreferencesUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if payload.theme is not None:
        user.theme = payload.theme
    if payload.lang is not None:
        user.lang = payload.lang
    db.commit()
    db.refresh(user)
    return {"theme": user.theme, "lang": user.lang}


@router.post("/account/bank-connect", summary="Toggle demo bank connection status")
def connect_demo_bank(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    user.bank_connected = True
    db.commit()
    return {"bankConnected": user.bank_connected}


@router.post("/account/upgrade", summary="Activate demo premium subscription")
def upgrade_demo_subscription(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    user.subscription_tier = "premium"
    db.commit()
    return {"subscription": user.subscription_tier}


@router.post("/account/demo-data", summary="Seed starter demo transactions, budgets, and goals")
def load_demo_data(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    seed_demo_data(db, user)
    db.commit()
    return build_bootstrap_payload(db, user)


@router.post("/account/reset-data", summary="Clear all transactions, budgets, goals, and recurring rules for the current user")
def reset_account_data(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    db.query(Transaction).filter(Transaction.user_id == user.id).delete(synchronize_session=False)
    db.query(Budget).filter(Budget.user_id == user.id).delete(synchronize_session=False)
    db.query(Goal).filter(Goal.user_id == user.id).delete(synchronize_session=False)
    db.query(RecurringTransaction).filter(RecurringTransaction.user_id == user.id).delete(synchronize_session=False)
    db.commit()
    return build_bootstrap_payload(db, user)
