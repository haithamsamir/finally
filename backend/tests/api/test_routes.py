"""API route tests against the full app with the simulator and a temp DB."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    """App client with a fresh DB, simulator market data and mock LLM."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("MASSIVE_API_KEY", "")
    monkeypatch.setenv("LLM_MOCK", "true")
    from app.main import app
    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_fresh_portfolio(client):
    p = client.get("/api/portfolio").json()
    assert p["cash_balance"] == 10000.0 and p["positions"] == []
    assert p["valuation_complete"] is True
    assert client.get("/api/portfolio/history").json()[0]["total_value"] == 10000.0


def test_watchlist_default_and_prices(client):
    wl = client.get("/api/watchlist").json()
    assert len(wl) == 10 and all(w["price"] is not None for w in wl)


def test_watchlist_add_remove_idempotent(client):
    assert client.post("/api/watchlist", json={"ticker": "pypl"}).json() == {"ticker": "PYPL"}
    assert client.post("/api/watchlist", json={"ticker": "PYPL"}).status_code == 200
    assert client.delete("/api/watchlist/PYPL").json() == {"ticker": "PYPL"}
    assert client.delete("/api/watchlist/PYPL").status_code == 200
    assert "PYPL" not in [w["ticker"] for w in client.get("/api/watchlist").json()]


def test_watchlist_invalid_ticker(client):
    r = client.post("/api/watchlist", json={"ticker": "BRK.B"})
    assert r.status_code == 400 and r.json() == {"detail": "Invalid ticker"}


def test_trade_buy_then_sell(client):
    r = client.post("/api/portfolio/trade", json={"ticker": "AAPL", "quantity": 2, "side": "buy"})
    assert r.status_code == 200
    assert set(r.json()) == {"id", "ticker", "side", "quantity", "price", "executed_at"}
    assert client.get("/api/portfolio").json()["positions"][0]["ticker"] == "AAPL"
    r = client.post("/api/portfolio/trade", json={"ticker": "AAPL", "quantity": 2, "side": "sell"})
    assert r.status_code == 200
    assert client.get("/api/portfolio").json()["positions"] == []


def test_trade_insufficient_cash(client):
    r = client.post("/api/portfolio/trade", json={"ticker": "AAPL", "quantity": 1e6, "side": "buy"})
    assert r.status_code == 400 and r.json()["detail"].startswith("Insufficient cash")


def test_validation_error_is_400_string(client):
    r = client.post("/api/portfolio/trade", json={"ticker": "AAPL", "side": "hold"})
    assert r.status_code == 400 and isinstance(r.json()["detail"], str)


def test_chat_mock_buy(client):
    r = client.post("/api/chat", json={"message": "buy something"})
    assert r.status_code == 200
    assert r.json()["actions"][0]["status"] == "executed"
    assert len(client.get("/api/chat").json()) == 2
