from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ..models import User
from ..security import get_current_user
from ..services.exchange import get_exchange_rates

router = APIRouter(prefix="/api/tools", tags=["Financial Tools"])


@router.get("/exchange-rates", summary="Fetch live currency exchange rates (cached 1h with offline fallback)")
async def exchange_rates(
    base: str = Query(default="USD", min_length=3, max_length=6),
    target: str = Query(default="EGP", min_length=3, max_length=6),
    _user: User = Depends(get_current_user),
) -> dict:
    return await get_exchange_rates(base=base, target=target)
