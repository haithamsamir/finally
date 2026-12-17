"""Tests for trade execution, valuation, snapshots and tracked tickers."""

import asyncio
import contextlib

import pytest

from app import db
from app.market import PriceCache
from app.portfolio import service
from app.portfolio.service import TradeError


class FakeSource:
    """Records tracked tickers; optionally prices new tickers like the simulator."""

    def __init__(self, cache: PriceCache, auto_price: bool = True):
        self.cache = cache
        self.auto_price = auto_price
        self.tickers: set[str] = set()

    async def add_ticker(self, ticker):
        self.tickers.add(ticker)
        if self.auto_price and self.cache.get_price(ticker) is None:
            self.cache.update(ticker, 100.0)

    async def remove_ticker(self, ticker):
        self.tickers.discard(ticker)
        self.cache.remove(ticker)


@pytest.fixture
def env(tmp_path):
    """Fresh seeded DB with AAPL priced at 100."""
    path = str(tmp_path / "t.db")
    with contextlib.closing(db.connect(path)) as conn:
        db.init_db(conn)
    cache = PriceCache()
    cache.update("AAPL", 100.0)
    source = FakeSource(cache)
    service.init(path, cache, source)
    return cache, source


def cash():
    return service.get_portfolio()["cash_balance"]


async def test_buy_reduces_cash_and_creates_position(env):
    trade = await service.execute_trade("aapl", 10, "buy")
    assert trade["ticker"] == "AAPL" and trade["price"] == 100.0
    p = service.get_portfolio()
    assert p["cash_balance"] == 9000.0
    assert p["positions"][0]["quantity"] == 10


async def test_weighted_average_cost(env):
    cache, _ = env
    await service.execute_trade("AAPL", 10, "buy")
    cache.update("AAPL", 200.0)
    await service.execute_trade("AAPL", 10, "buy")
    pos = service.get_portfolio()["positions"][0]
    assert pos["avg_cost"] == 150.0
    assert pos["unrealized_pnl"] == 1000.0
    assert pos["pnl_percent"] == pytest.approx(33.33)


async def test_insufficient_cash(env):
    with pytest.raises(TradeError, match=r"need \$20,000\.00, have \$10,000\.00"):
        await service.execute_trade("AAPL", 200, "buy")
    assert cash() == 10000.0


async def test_sell_more_than_owned(env):
    await service.execute_trade("AAPL", 1, "buy")
    with pytest.raises(TradeError, match="Insufficient shares"):
        await service.execute_trade("AAPL", 2, "sell")


async def test_sell_at_loss_keeps_avg_cost(env):
    cache, _ = env
    await service.execute_trade("AAPL", 10, "buy")
    cache.update("AAPL", 80.0)
    await service.execute_trade("AAPL", 4, "sell")
    p = service.get_portfolio()
    assert p["cash_balance"] == 9320.0
    assert p["positions"][0]["avg_cost"] == 100.0
    assert p["positions"][0]["unrealized_pnl"] == -120.0


async def test_sell_fractional_to_zero_deletes_position(env):
    await service.execute_trade("AAPL", 0.1, "buy")
    await service.execute_trade("AAPL", 0.2, "buy")
    await service.execute_trade("AAPL", 0.3, "sell")
    assert service.get_portfolio()["positions"] == []


async def test_quantity_rounding_to_zero_rejected(env):
    with pytest.raises(TradeError, match="greater than 0"):
        await service.execute_trade("AAPL", 0.00001, "buy")


async def test_invalid_ticker(env):
    with pytest.raises(TradeError, match="Invalid ticker"):
        await service.execute_trade("BRK.B", 1, "buy")


async def test_no_price_available_keeps_watchlist_add(env):
    cache, source = env
    source.auto_price = False
    with pytest.raises(TradeError, match="No price available for PYPL"):
        await service.execute_trade("PYPL", 1, "buy")
    assert "PYPL" in [w["ticker"] for w in service.get_watchlist()]


async def test_buy_unwatched_adds_to_watchlist(env):
    await service.execute_trade("PYPL", 1, "buy")
    assert "PYPL" in [w["ticker"] for w in service.get_watchlist()]


async def test_sell_unwatched_does_not_add_to_watchlist(env):
    _, source = env
    await service.execute_trade("PYPL", 2, "buy")
    await service.remove_from_watchlist("PYPL")
    await service.execute_trade("PYPL", 1, "sell")
    assert "PYPL" not in [w["ticker"] for w in service.get_watchlist()]
    assert "PYPL" in source.tickers  # partial sale: still tracked
    await service.execute_trade("PYPL", 1, "sell")
    assert "PYPL" not in source.tickers  # sold to zero: tracking stops


async def test_remove_held_ticker_keeps_price(env):
    cache, source = env
    source.tickers.add("AAPL")
    await service.execute_trade("AAPL", 1, "buy")
    await service.remove_from_watchlist("AAPL")
    assert cache.get_price("AAPL") == 100.0 and "AAPL" in source.tickers


async def test_remove_unheld_ticker_stops_tracking(env):
    _, source = env
    await service.add_to_watchlist("PYPL")
    await service.remove_from_watchlist("PYPL")
    assert "PYPL" not in source.tickers


async def test_trade_records_snapshot(env):
    await service.execute_trade("AAPL", 1, "buy")
    assert service.get_history()[-1]["total_value"] == 10000.0


async def test_unpriced_holding_incomplete_and_no_snapshot(env):
    cache, _ = env
    await service.execute_trade("AAPL", 1, "buy")
    before = len(service.get_history())
    cache.remove("AAPL")
    p = service.get_portfolio()
    assert p["valuation_complete"] is False
    assert p["positions"][0]["current_price"] is None
    assert p["total_value"] == 9900.0
    assert service.snapshot() is False
    assert len(service.get_history()) == before


async def test_failed_first_poll_then_recovery_has_no_partial_history(env):
    cache, source = env
    await service.execute_trade("AAPL", 10, "buy")
    cache.remove("AAPL")  # simulates a restart where the first poll failed
    service.snapshot()
    cache.update("AAPL", 100.0)  # recovery
    service.snapshot()
    assert all(s["total_value"] == 10000.0 for s in service.get_history())


async def test_simultaneous_buys_cannot_overspend(env):
    results = await asyncio.gather(
        *[asyncio.to_thread(asyncio.run, service.execute_trade("AAPL", 60, "buy")) for _ in range(4)],
        return_exceptions=True,
    )
    assert sum(not isinstance(r, Exception) for r in results) == 1
    assert all(isinstance(r, (dict, TradeError)) for r in results)
    assert cash() == 4000.0
