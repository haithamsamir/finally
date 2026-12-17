"""Fakes for the portfolio service and an in-memory DB."""

from contextlib import nullcontext

import pytest

from app import db
from app.portfolio import service as portfolio


@pytest.fixture
def conn():
    """Fresh seeded in-memory database."""
    c = db.connect(":memory:")
    db.init_db(c)
    return c


@pytest.fixture
def calls(monkeypatch, conn):
    """Replace portfolio functions with fakes; returns the call log."""
    log = []

    async def execute_trade(ticker, quantity, side):
        log.append(("trade", ticker, side, quantity))
        if ticker == "FAIL":
            raise portfolio.TradeError("Insufficient cash")
        return {"id": "t1", "ticker": ticker.upper(), "side": side, "quantity": quantity,
                "price": 190.5, "executed_at": "2026-12-11T14:30:00Z"}

    async def add_to_watchlist(ticker):
        log.append(("add", ticker))
        if "." in ticker:
            raise portfolio.TradeError("Invalid ticker")
        return ticker.upper()

    async def remove_from_watchlist(ticker):
        log.append(("remove", ticker))
        return ticker.upper()

    monkeypatch.setattr(portfolio, "execute_trade", execute_trade)
    monkeypatch.setattr(portfolio, "add_to_watchlist", add_to_watchlist)
    monkeypatch.setattr(portfolio, "remove_from_watchlist", remove_from_watchlist)
    monkeypatch.setattr(portfolio, "get_portfolio", lambda: {"cash_balance": 10000.0, "positions": []})
    monkeypatch.setattr(portfolio, "get_watchlist", lambda: [{"ticker": "AAPL", "price": 190.0}])
    monkeypatch.setattr(portfolio, "connect", lambda: nullcontext(conn))
    return log
