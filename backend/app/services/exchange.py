from __future__ import annotations

import time
from datetime import datetime, timezone

import httpx

from ..config import settings

# Fallback rates relative to USD in case outbound network is unavailable
FALLBACK_USD_RATES: dict[str, float] = {
    "USD": 1.0,
    "EGP": 49.5,
    "EUR": 0.92,
    "GBP": 0.79,
    "SAR": 3.75,
    "AED": 3.6725,
    "KWD": 0.307,
    "QAR": 3.64,
    "JOD": 0.709,
    "TRY": 34.5,
}

_RATE_CACHE: dict[str, tuple[float, dict[str, float], str, str]] = {}


def _compute_pair(rates: dict[str, float], base: str, target: str) -> float:
    if base == target:
        return 1.0
    if base in rates and target in rates and rates[base] > 0:
        return round(rates[target] / rates[base], 6)
    return 1.0


async def get_exchange_rates(base: str = "USD", target: str = "EGP") -> dict:
    base_code = base.strip().upper() or "USD"
    target_code = target.strip().upper() or "EGP"
    now = time.time()

    cached = _RATE_CACHE.get(base_code)
    if cached and (now - cached[0]) < settings.EXCHANGE_CACHE_TTL_SECONDS:
        _, rates, source, updated_at = cached
        return {
            "base": base_code,
            "target": target_code,
            "rate": rates.get(target_code) or _compute_pair(FALLBACK_USD_RATES, base_code, target_code),
            "rates": rates,
            "source": source,
            "updated_at": updated_at,
            "cached": True,
        }

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"https://open.er-api.com/v6/latest/{base_code}")
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("result") == "success" and isinstance(payload.get("rates"), dict):
                rates = {k: float(v) for k, v in payload["rates"].items()}
                updated_at = payload.get("time_last_update_utc") or datetime.now(timezone.utc).isoformat()
                _RATE_CACHE[base_code] = (now, rates, "open.er-api.com", updated_at)
                return {
                    "base": base_code,
                    "target": target_code,
                    "rate": round(float(rates.get(target_code, 1.0)), 6),
                    "rates": rates,
                    "source": "open.er-api.com",
                    "updated_at": updated_at,
                    "cached": False,
                }
    except Exception:
        pass

    # Fallback calculation using USD pivot
    fallback_rates = {
        cur: _compute_pair(FALLBACK_USD_RATES, base_code, cur)
        for cur in FALLBACK_USD_RATES
    }
    return {
        "base": base_code,
        "target": target_code,
        "rate": fallback_rates.get(target_code, 1.0),
        "rates": fallback_rates,
        "source": "fallback",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "cached": False,
    }
