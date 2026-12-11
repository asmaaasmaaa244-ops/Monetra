from __future__ import annotations

from datetime import date
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Use an isolated test database before importing app modules
BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DB_PATH = BACKEND_DIR / "test_monetra.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["MONETRA_DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import _resolve_database_url  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


def test_postgres_url_normalization(monkeypatch):
    monkeypatch.delenv("MONETRA_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@host:5432/monetra")
    assert _resolve_database_url() == "postgresql+psycopg://user:pass@host:5432/monetra"

    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@host:5432/monetra")
    assert _resolve_database_url() == "postgresql+psycopg://user:pass@host:5432/monetra"


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_docs_and_frontend(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    docs = client.get("/docs")
    assert docs.status_code == 200

    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "/api/auth/login" in openapi.json()["paths"]

    home = client.get("/")
    assert home.status_code == 200
    assert "Monetra" in home.text

    js = client.get("/js/app.js")
    assert js.status_code == 200
    assert "/api/bootstrap" in js.text


def test_auth_register_login_logout_and_change_password(client: TestClient):
    # Unauthenticated access is blocked
    assert client.get("/api/auth/me").status_code == 401

    # Short password rejected
    bad_reg = client.post(
        "/api/auth/register",
        json={"name": "Sara Ali", "email": "sara@example.com", "password": "123"},
    )
    assert bad_reg.status_code == 422

    # Successful registration
    reg = client.post(
        "/api/auth/register",
        json={"name": "Sara Ali", "email": "sara@example.com", "password": "Password123"},
    )
    assert reg.status_code == 201
    token1 = reg.json()["access_token"]
    assert reg.json()["user"]["email"] == "sara@example.com"

    # Duplicate email conflict
    dup = client.post(
        "/api/auth/register",
        json={"name": "Sara Ali", "email": "sara@example.com", "password": "Password123"},
    )
    assert dup.status_code == 409

    # /me returns user
    me = client.get("/api/auth/me", headers=_auth_header(token1))
    assert me.status_code == 200
    assert me.json()["name"] == "Sara Ali"

    # Logout revokes token1
    out = client.post("/api/auth/logout", headers=_auth_header(token1))
    assert out.status_code == 200
    assert client.get("/api/auth/me", headers=_auth_header(token1)).status_code == 401

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "sara@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Login succeeds
    login = client.post(
        "/api/auth/login",
        json={"email": "sara@example.com", "password": "Password123"},
    )
    assert login.status_code == 200
    token2 = login.json()["access_token"]

    # Change password
    bad_cp = client.post(
        "/api/auth/change-password",
        headers=_auth_header(token2),
        json={"current_password": "Wrong", "new_password": "NewPassword123"},
    )
    assert bad_cp.status_code == 400

    cp = client.post(
        "/api/auth/change-password",
        headers=_auth_header(token2),
        json={"current_password": "Password123", "new_password": "NewPassword123"},
    )
    assert cp.status_code == 200

    # Old password fails, new password works
    assert client.post(
        "/api/auth/login",
        json={"email": "sara@example.com", "password": "Password123"},
    ).status_code == 401
    assert client.post(
        "/api/auth/login",
        json={"email": "sara@example.com", "password": "NewPassword123"},
    ).status_code == 200


def test_full_financial_workflow(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={"name": "Omar Khaled", "email": "omar@example.com", "password": "StrongPass99"},
    )
    assert reg.status_code == 201
    headers = _auth_header(reg.json()["access_token"])

    # Bootstrap creates default wallets
    boot = client.get("/api/bootstrap", headers=headers)
    assert boot.status_code == 200
    assert {w["name"] for w in boot.json()["wallets"]} == {"Cash", "Bank", "Card"}

    # Update profile & preferences
    prof = client.put(
        "/api/profile",
        headers=headers,
        json={"types": ["freelancer", "business"], "currency": "USD"},
    )
    assert prof.status_code == 200
    assert prof.json()["currency"] == "USD"
    assert prof.json()["types"] == ["freelancer", "business"]

    pref = client.put("/api/preferences", headers=headers, json={"theme": "dark", "lang": "ar"})
    assert pref.status_code == 200
    assert pref.json() == {"theme": "dark", "lang": "ar"}

    # Create transactions + auto-categorization + smart alert
    today_iso = date.today().isoformat()
    tx1 = client.post(
        "/api/transactions",
        headers=headers,
        json={"t": "Supermarket grocery", "amount": 100, "kind": "expense", "d": today_iso, "wallet": "Cash"},
    )
    assert tx1.status_code == 201
    assert tx1.json()["transaction"]["cat"] == "Food"
    assert tx1.json()["transaction"]["amt"] == -100.0

    # Huge expense triggers smart alert (> 3x average)
    tx2 = client.post(
        "/api/transactions",
        headers=headers,
        json={"t": "New phone", "amount": 1000, "kind": "expense", "cat": "Shopping", "d": today_iso, "wallet": "Card"},
    )
    assert tx2.status_code == 201
    assert tx2.json()["smart_alert"] is not None

    # Update transaction
    tx1_id = tx1.json()["transaction"]["id"]
    upd = client.put(
        f"/api/transactions/{tx1_id}",
        headers=headers,
        json={"t": "Supermarket grocery", "amount": 150, "kind": "expense", "cat": "Food", "d": today_iso, "wallet": "Cash"},
    )
    assert upd.status_code == 200
    assert upd.json()["amt"] == -150.0

    # Owner transfer creates 2 paired legs; deleting 1 deletes both
    xfer = client.post(
        "/api/transactions/transfer",
        headers=headers,
        json={"t": "Owner draw", "amount": 500, "direction": "draw", "d": today_iso, "from_wallet": "Bank", "to_wallet": "Cash"},
    )
    assert xfer.status_code == 201
    legs = xfer.json()
    assert len(legs) == 2
    assert legs[0]["pair"] == legs[1]["pair"]

    del_xfer = client.delete(f"/api/transactions/{legs[0]['id']}", headers=headers)
    assert del_xfer.status_code == 200
    assert del_xfer.json()["deleted"] == 2

    # CSV Export
    csv_resp = client.get("/api/transactions/export/csv", headers=headers)
    assert csv_resp.status_code == 200
    assert "Supermarket grocery" in csv_resp.text

    # Budgets & 80%+ alert
    b_up = client.put("/api/budgets", headers=headers, json={"scope": "personal", "category": "Food", "limit": 160})
    assert b_up.status_code == 200
    b_list = client.get("/api/budgets", headers=headers)
    assert b_list.status_code == 200
    assert len(b_list.json()["alerts"]) == 1

    # Goals & contribution
    g_cr = client.post("/api/goals", headers=headers, json={"name": "Emergency Fund", "target": 5000, "saved": 1000})
    assert g_cr.status_code == 201
    goal_id = g_cr.json()["id"]
    g_add = client.post(f"/api/goals/{goal_id}/contribute", headers=headers, json={"amount": 500})
    assert g_add.status_code == 200
    assert g_add.json()["saved"] == 1500.0

    # Recurring rule & run due
    r_cr = client.post(
        "/api/recurring",
        headers=headers,
        json={"t": "Internet bill", "amount": 300, "frequency": "monthly", "next": today_iso},
    )
    assert r_cr.status_code == 201
    assert r_cr.json()["cat"] == "Bills"

    r_run = client.post("/api/recurring/run-due", headers=headers)
    assert r_run.status_code == 200
    assert r_run.json()["added_count"] == 1

    # Wallets create + delete reassigns transactions
    w_cr = client.post("/api/wallets", headers=headers, json={"name": "SavingsVault"})
    assert w_cr.status_code == 201
    w_dup = client.post("/api/wallets", headers=headers, json={"name": "savingsvault"})
    assert w_dup.status_code == 409
    w_del = client.delete(f"/api/wallets/{w_cr.json()['id']}", headers=headers)
    assert w_del.status_code == 200

    # Reports summary
    rep = client.get("/api/reports/summary", headers=headers)
    assert rep.status_code == 200
    assert rep.json()["expenses"] > 0

    # Live exchange rate endpoint
    fx = client.get("/api/tools/exchange-rates?base=USD&target=EGP", headers=headers)
    assert fx.status_code == 200
    assert fx.json()["rate"] > 0

    # Reset account data clears transactions, budgets, goals, and recurring while keeping wallets
    reset = client.post("/api/account/reset-data", headers=headers)
    assert reset.status_code == 200
    assert reset.json()["tx"] == []
    assert reset.json()["budgets"] == {}
    assert reset.json()["goals"] == []
    assert reset.json()["recurring"] == []
    assert len(reset.json()["wallets"]) >= 3
