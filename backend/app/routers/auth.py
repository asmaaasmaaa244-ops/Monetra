from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import RevokedToken, User
from ..schemas import (
    VALID_PROFILES,
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    UserOut,
)
from ..security import (
    create_access_token,
    get_auth_context,
    get_current_user,
    hash_password,
    verify_password,
)
from ..services.finance import (
    compute_plan,
    ensure_default_wallets,
    seed_demo_data,
    serialize_user,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new Monetra account",
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> dict:
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    types = [t for t in (payload.types or ["student"]) if t in VALID_PROFILES] or ["student"]
    plan = compute_plan(types)

    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        types_json=json.dumps(types),
        active_type=types[0],
        active_tool=types[0],
        plan_json=json.dumps(plan),
    )
    db.add(user)
    db.flush()

    ensure_default_wallets(db, user.id)
    if payload.seed_demo:
        seed_demo_data(db, user)

    db.commit()
    db.refresh(user)

    token, _, _ = create_access_token(user.id)
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(user)}


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Sign in with email and password",
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> dict:
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token, _, _ = create_access_token(user.id)
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(user)}


@router.post("/logout", summary="Revoke current JWT session token")
def logout(
    ctx: tuple[User, dict] = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    user, token_payload = ctx
    jti = token_payload["jti"]
    exp_ts = token_payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp_ts, tz=timezone.utc)
        if exp_ts
        else datetime.now(timezone.utc)
    )
    if db.get(RevokedToken, jti) is None:
        db.add(RevokedToken(jti=jti, user_id=user.id, expires_at=expires_at))
        db.commit()
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserOut, summary="Get authenticated user profile")
def me(user: User = Depends(get_current_user)) -> dict:
    return serialize_user(user)


@router.post("/change-password", summary="Change authenticated user's password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password.",
        )
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully."}
