from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

VALID_CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Shopping",
    "Health",
    "Education",
    "Entertainment",
    "Income",
    "Transfer",
    "Other",
]

VALID_PROFILES = ["student", "housewife", "freelancer", "business", "expat"]
ScopeType = Literal["personal", "business"]
FreqType = Literal["monthly", "weekly"]


def _validate_email_str(v: str) -> str:
    cleaned = v.strip().lower()
    if "@" not in cleaned or "." not in cleaned.split("@")[-1] or " " in cleaned:
        raise ValueError("Invalid email address")
    return cleaned


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80, examples=["Ahmed Hassan"])
    email: str = Field(..., examples=["ahmed@example.com"])
    password: str = Field(..., min_length=8, max_length=128, examples=["StrongPass123"])
    types: list[str] | None = Field(default=None, examples=[["student"]])
    seed_demo: bool = Field(default=False, description="Optionally populate sample transactions and budgets")

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        s = v.strip()
        if len(s) < 2:
            raise ValueError("Name must be at least 2 characters")
        return s

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email_str(v)


class LoginRequest(BaseModel):
    email: str = Field(..., examples=["ahmed@example.com"])
    password: str = Field(..., min_length=1, max_length=128, examples=["StrongPass123"])

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email_str(v)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    types: list[str]
    type: str
    activeTool: str
    plan: list[int]
    currency: str
    theme: str
    lang: str
    bankConnected: bool
    subscription: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    types: list[str] | None = None
    activeTool: str | None = None
    plan: list[int] | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=8)


class PreferencesUpdateRequest(BaseModel):
    theme: Literal["light", "dark"] | None = None
    lang: Literal["en", "ar"] | None = None


class TransactionCreate(BaseModel):
    t: str = Field(..., min_length=1, max_length=120, description="Transaction description")
    amount: float = Field(..., gt=0, description="Positive magnitude; sign is determined by kind")
    kind: Literal["expense", "income"] = "expense"
    cat: str | None = Field(default=None, description="Category (omit or empty to auto-detect)")
    d: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="Date in YYYY-MM-DD format")
    wallet: str = Field(default="Cash", min_length=1, max_length=60)
    scope: ScopeType = "personal"


class TransactionUpdate(BaseModel):
    t: str = Field(..., min_length=1, max_length=120)
    amount: float = Field(..., gt=0)
    kind: Literal["expense", "income"] = "expense"
    cat: str | None = None
    d: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    wallet: str = Field(default="Cash", min_length=1, max_length=60)
    scope: ScopeType = "personal"


class OwnerTransferCreate(BaseModel):
    t: str = Field(..., min_length=1, max_length=120)
    amount: float = Field(..., gt=0)
    direction: Literal["draw", "contrib"]
    d: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    from_wallet: str = Field(default="Bank", min_length=1, max_length=60)
    to_wallet: str = Field(default="Cash", min_length=1, max_length=60)


class TransactionOut(BaseModel):
    id: str
    t: str
    amt: float
    cat: str
    d: str
    wallet: str
    scope: str
    xfer: str | None = None
    pair: str | None = None


class TransactionCreateResponse(BaseModel):
    transaction: TransactionOut
    smart_alert: str | None = None


class RecurringCreate(BaseModel):
    t: str = Field(..., min_length=1, max_length=120)
    amount: float = Field(..., gt=0)
    frequency: FreqType = "monthly"
    next: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    cat: str | None = None
    wallet: str | None = None
    scope: ScopeType = "personal"


class RecurringOut(BaseModel):
    id: str
    t: str
    amt: float
    cat: str
    frequency: str
    next: str
    day: int | None = None
    wallet: str
    scope: str


class BudgetUpsert(BaseModel):
    scope: ScopeType = "personal"
    category: str = Field(..., min_length=1, max_length=32)
    limit: float = Field(..., gt=0)


class GoalCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    target: float = Field(..., gt=0)
    saved: float = Field(default=0, ge=0)
    scope: ScopeType = "personal"


class GoalUpdate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    target: float = Field(..., gt=0)
    saved: float = Field(default=0, ge=0)
    scope: ScopeType = "personal"


class GoalContribute(BaseModel):
    amount: float = Field(..., gt=0)


class GoalOut(BaseModel):
    id: str
    name: str
    target: float
    saved: float
    scope: str


class WalletCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)


class WalletOut(BaseModel):
    id: str
    name: str
    balance: float
