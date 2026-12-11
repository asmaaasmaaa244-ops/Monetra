from __future__ import annotations

import calendar
import json
import re
from datetime import date, timedelta

from sqlalchemy.orm import Session

from ..models import Budget, Goal, Transaction, User, Wallet

PROFILE_SPLITS: dict[str, list[int]] = {
    "student": [55, 25, 20],
    "housewife": [60, 20, 20],
    "freelancer": [45, 20, 35],
    "business": [45, 20, 35],
    "expat": [50, 25, 25],
}

CAT_KEYS: dict[str, list[str]] = {
    "Food": [
        "grocer", "grocery", "groceries", "food", "restaurant", "cafe",
        "market", "مطعم", "اكل", "طعام", "بقالة",
    ],
    "Transport": [
        "uber", "bus", "metro", "fuel", "taxi", "careem",
        "مواصلات", "بنزين", "تاكسي",
    ],
    "Bills": [
        "electric", "electricity", "water", "internet", "rent", "bill",
        "كهرباء", "مياه", "انترنت", "إيجار",
    ],
    "Shopping": ["shop", "mall", "clothes", "شراء", "ملابس", "تسوق"],
    "Health": ["pharmacy", "doctor", "hospital", "دواء", "صيدلية", "دكتور"],
    "Education": ["course", "book", "university", "school", "كورس", "كتاب", "جامعة"],
    "Entertainment": ["cinema", "game", "movie", "سينما", "لعبة"],
    "Income": ["salary", "freelance", "bonus", "income", "مرتب", "راتب", "دخل"],
}


def auto_categorize(text: str, kind: str = "expense") -> str:
    if kind == "income":
        return "Income"
    lowered = text.lower()
    for cat, words in CAT_KEYS.items():
        if cat == "Income":
            continue
        for w in words:
            if w.isascii() and w.isalpha():
                if re.search(rf"\b{re.escape(w)}(s|es|ing|ping)?\b", lowered):
                    return cat
            elif w in lowered:
                return cat
    return "Other"


def compute_plan(types: list[str]) -> list[int]:
    valid = [t for t in types if t in PROFILE_SPLITS] or ["student"]
    return [
        round(sum(PROFILE_SPLITS[t][i] for t in valid) / len(valid))
        for i in range(3)
    ]


def advance_recurring_date(current_iso: str, frequency: str, day_of_month: int | None) -> tuple[str, int | None]:
    d = date.fromisoformat(current_iso)
    if frequency == "weekly":
        return (d + timedelta(days=7)).isoformat(), day_of_month
    target_day = day_of_month or d.day
    year = d.year + (1 if d.month == 12 else 0)
    month = 1 if d.month == 12 else d.month + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(target_day, last_day)).isoformat(), target_day


def ensure_default_wallets(db: Session, user_id: str) -> None:
    existing = {w.name for w in db.query(Wallet).filter(Wallet.user_id == user_id).all()}
    for default_name in ("Cash", "Bank", "Card"):
        if default_name not in existing:
            db.add(Wallet(user_id=user_id, name=default_name))


def seed_demo_data(db: Session, user: User) -> None:
    """Populate starter sample transactions, budgets, and a saving goal if user has none."""
    ensure_default_wallets(db, user.id)
    today_d = date.today()
    first_of_month = today_d.replace(day=1)

    def offset_iso(offset: int) -> str:
        return (first_of_month + timedelta(days=offset)).isoformat()

    if db.query(Transaction).filter(Transaction.user_id == user.id).count() == 0:
        samples = [
            ("Groceries", -450.0, "Food", offset_iso(0), "Cash"),
            ("Salary", 8000.0, "Income", offset_iso(0), "Bank"),
            ("Uber", -85.0, "Transport", offset_iso(-1), "Card"),
            ("Electricity bill", -600.0, "Bills", offset_iso(-2), "Bank"),
            ("Cafe", -120.0, "Food", offset_iso(-3), "Cash"),
            ("Mall shopping", -900.0, "Shopping", offset_iso(-4), "Card"),
        ]
        for title, amount, cat, tx_date, wallet in samples:
            db.add(
                Transaction(
                    user_id=user.id,
                    title=title,
                    amount=amount,
                    category=cat,
                    tx_date=tx_date,
                    wallet=wallet,
                    scope="personal",
                )
            )

    if db.query(Budget).filter(Budget.user_id == user.id).count() == 0:
        default_budgets = {
            "Food": 3000.0,
            "Transport": 800.0,
            "Bills": 2000.0,
            "Shopping": 1000.0,
            "Health": 500.0,
            "Education": 1000.0,
            "Entertainment": 500.0,
        }
        for cat, limit in default_budgets.items():
            db.add(Budget(user_id=user.id, scope="personal", category=cat, limit_amount=limit))

    if db.query(Goal).filter(Goal.user_id == user.id).count() == 0:
        db.add(Goal(user_id=user.id, name="New laptop", target=20000.0, saved=11000.0, scope="personal"))


def serialize_user(user: User) -> dict:
    try:
        types = json.loads(user.types_json)
        if not isinstance(types, list) or not types:
            types = [user.active_type or "student"]
    except Exception:
        types = [user.active_type or "student"]

    try:
        plan = json.loads(user.plan_json)
        if not isinstance(plan, list) or len(plan) != 3:
            plan = compute_plan(types)
    except Exception:
        plan = compute_plan(types)

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "types": types,
        "type": user.active_type,
        "activeTool": user.active_tool,
        "plan": plan,
        "currency": user.currency,
        "theme": user.theme,
        "lang": user.lang,
        "bankConnected": user.bank_connected,
        "subscription": user.subscription_tier,
    }


def serialize_tx(tx: Transaction) -> dict:
    return {
        "id": tx.id,
        "t": tx.title,
        "amt": tx.amount,
        "cat": tx.category,
        "d": tx.tx_date,
        "wallet": tx.wallet,
        "scope": tx.scope,
        "xfer": tx.xfer,
        "pair": tx.pair,
    }
