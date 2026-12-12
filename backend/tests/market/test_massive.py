"""Tests for MassiveDataSource.

Responses go through the client's own parser, so a wrong field name fails here.
"""

import json
from datetime import date
from unittest.mock import MagicMock

import pytest
from massive.exceptions import BadResponse
from massive.rest.models import GroupedDailyAgg, TickerSnapshot

from app.market.cache import PriceCache
from app.market.massive_client import MassiveDataSource, snapshot_price, snapshot_timestamp

TRADE_NS = 1605195918306274000
NOT_AUTHORIZED = BadResponse('{"status": "NOT_AUTHORIZED", "message": "Upgrade your plan"}')


def _snapshot(ticker: str = "AAPL", **fields) -> TickerSnapshot:
    """Parse a snapshot from API-shaped JSON fields."""
    return TickerSnapshot.from_dict({"ticker": ticker, **fields})


def _traded(ticker: str, price: float) -> TickerSnapshot:
    return _snapshot(ticker, lastTrade={"p": price, "t": TRADE_NS})


def _bar(ticker: str, close: float) -> GroupedDailyAgg:
    return GroupedDailyAgg.from_dict({"T": ticker, "c": close})


@pytest.fixture
def cache() -> PriceCache:
    return PriceCache()


@pytest.fixture
def source(cache) -> MassiveDataSource:
    """A source tracking AAPL, with a fake client and no automatic polling."""
    source = MassiveDataSource(api_key="test-key", price_cache=cache, poll_interval=60.0)
    source._client = MagicMock()
    source._tickers = ["AAPL"]
    return source


class TestSnapshotParsing:
    """Choosing a price and timestamp from a snapshot."""

    def test_prefers_last_trade(self):
        snap = _snapshot(lastTrade={"p": 4.0}, min={"c": 3.0}, day={"c": 2.0}, prevDay={"c": 1.0})
        assert snapshot_price(snap) == 4.0

    def test_uses_minute_bar_without_trades(self):
        assert snapshot_price(_snapshot(min={"c": 3.0}, day={"c": 2.0})) == 3.0

    def test_uses_day_bar_without_minute_bar(self):
        assert snapshot_price(_snapshot(day={"c": 2.0}, prevDay={"c": 1.0})) == 2.0

    def test_uses_previous_close_when_bars_are_zero(self):
        snap = _snapshot(min={"c": 0}, day={"c": 0}, prevDay={"c": 1.0})
        assert snapshot_price(snap) == 1.0

    def test_no_price(self):
        assert snapshot_price(_snapshot()) is None

    def test_trade_time_converted_from_nanoseconds(self):
        assert snapshot_timestamp(_traded("AAPL", 1.0)) == pytest.approx(1605195918.306274)

    def test_updated_time_used_without_trades(self):
        assert snapshot_timestamp(_snapshot(updated=TRADE_NS)) == pytest.approx(1605195918.306274)


class TestRequest:
    """The HTTP request built by the real client."""

    async def test_snapshot_url(self, cache):
        source = MassiveDataSource(api_key="test-key", price_cache=cache)
        source._tickers = ["AAPL", "MSFT"]
        body = {"status": "OK", "tickers": [{"ticker": "AAPL", "lastTrade": {"p": 120.47}}]}
        response = MagicMock(status=200, data=json.dumps(body).encode())
        source._client.client = MagicMock()
        source._client.client.request.return_value = response

        await source._poll_once()

        call = source._client.client.request.call_args
        assert call.args[1].endswith("/v2/snapshot/locale/us/markets/stocks/tickers")
        assert call.kwargs["fields"]["tickers"] == "AAPL,MSFT"
        assert call.kwargs["headers"]["Authorization"] == "Bearer test-key"
        assert cache.get_price("AAPL") == 120.47


class TestSnapshotPolling:
    async def test_updates_cache(self, source, cache):
        source._tickers = ["AAPL", "GOOGL"]
        source._client.get_snapshot_all.return_value = [
            _traded("AAPL", 190.50),
            _traded("GOOGL", 175.25),
        ]
        await source._poll_once()
        assert cache.get_price("AAPL") == 190.50
        assert cache.get_price("GOOGL") == 175.25

    async def test_snapshot_without_price_skipped(self, source, cache):
        source._tickers = ["AAPL", "BAD"]
        source._client.get_snapshot_all.return_value = [_snapshot("BAD"), _traded("AAPL", 190.50)]
        await source._poll_once()
        assert cache.get_price("AAPL") == 190.50
        assert cache.get("BAD") is None

    async def test_error_does_not_raise_or_change_mode(self, source, cache):
        source._client.get_snapshot_all.side_effect = [
            BadResponse('{"status": "ERROR"}'),
            [_traded("AAPL", 190.50)],
        ]
        await source._poll_once()
        assert cache.get("AAPL") is None

        await source._poll_once()
        assert cache.get_price("AAPL") == 190.50
        source._client.get_grouped_daily_aggs.assert_not_called()

    async def test_no_tickers_skips_poll(self, source):
        source._tickers = []
        await source._poll_once()
        source._client.get_snapshot_all.assert_not_called()

    async def test_ticker_removed_during_poll_stays_removed(self, source, cache):
        def remove_then_respond(*args):
            source._tickers = []
            return [_traded("AAPL", 190.50)]

        source._client.get_snapshot_all.side_effect = remove_then_respond
        await source._poll_once()
        assert cache.get("AAPL") is None


class TestEndOfDay:
    """Plans without snapshot access."""

    async def test_switches_to_closes(self, source, cache):
        source._client.get_snapshot_all.side_effect = NOT_AUTHORIZED
        source._client.get_grouped_daily_aggs.return_value = [_bar("AAPL", 119.49)]
        await source._poll_once()
        assert cache.get_price("AAPL") == 119.49

    async def test_later_polls_make_no_requests(self, source, cache):
        source._client.get_snapshot_all.side_effect = NOT_AUTHORIZED
        source._client.get_grouped_daily_aggs.return_value = [_bar("AAPL", 119.49)]
        await source._poll_once()
        version = cache.version

        await source._poll_once()
        assert source._client.get_snapshot_all.call_count == 1
        assert source._client.get_grouped_daily_aggs.call_count == 1
        assert cache.version == version

    async def test_added_ticker_priced_on_next_poll(self, source, cache):
        source._client.get_snapshot_all.side_effect = NOT_AUTHORIZED
        source._client.get_grouped_daily_aggs.return_value = [_bar("AAPL", 1.0), _bar("PYPL", 2.0)]
        await source._poll_once()
        assert cache.get("PYPL") is None

        await source.add_ticker("PYPL")
        await source._poll_once()
        assert cache.get_price("PYPL") == 2.0

    def test_steps_back_over_weekend(self, source):
        source._client.get_grouped_daily_aggs.side_effect = [[], [], [_bar("AAPL", 119.49)]]
        monday = date(2026, 12, 14)
        assert source._fetch_latest_closes(monday) == {"AAPL": 119.49}
        assert source._client.get_grouped_daily_aggs.call_args.args == (date(2026, 12, 11),)


class TestLifecycle:
    async def test_start_polls_immediately(self, source, cache):
        source._client.get_snapshot_all.return_value = [_traded("AAPL", 190.50)]
        await source.start(["AAPL"])
        assert cache.get_price("AAPL") == 190.50
        await source.stop()

    async def test_stop_cancels_task(self, source):
        source._client.get_snapshot_all.return_value = []
        await source.start(["AAPL"])
        task = source._task
        await source.stop()
        assert task.cancelled()
        assert source._task is None

    async def test_stop_is_idempotent(self, source):
        await source.stop()
        await source.stop()

    async def test_add_ticker(self, source):
        await source.add_ticker("TSLA")
        await source.add_ticker("TSLA")
        assert source.get_tickers() == ["AAPL", "TSLA"]

    async def test_remove_ticker(self, source, cache):
        cache.update("AAPL", 190.00)
        await source.remove_ticker("AAPL")
        assert source.get_tickers() == []
        assert cache.get("AAPL") is None
