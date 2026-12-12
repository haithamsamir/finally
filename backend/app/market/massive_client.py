"""Massive (formerly Polygon.io) market data source."""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from massive import RESTClient
from massive.exceptions import BadResponse
from massive.rest.models import TickerSnapshot

from .cache import PriceCache
from .interface import MarketDataSource

logger = logging.getLogger(__name__)

NEW_YORK = ZoneInfo("America/New_York")
MAX_LOOKBACK_DAYS = 4  # Covers a three-day weekend
NS_PER_SECOND = 1_000_000_000


def snapshot_price(snap: TickerSnapshot) -> float | None:
    """Best available price: last trade, then minute bar, day bar, previous close."""
    candidates = (
        snap.last_trade and snap.last_trade.price,
        snap.min and snap.min.close,
        snap.day and snap.day.close,
        snap.prev_day and snap.prev_day.close,
    )
    return next((price for price in candidates if price), None)


def snapshot_timestamp(snap: TickerSnapshot) -> float | None:
    """Time of the snapshot in Unix seconds (the API sends nanoseconds)."""
    ns = (snap.last_trade and snap.last_trade.sip_timestamp) or snap.updated
    return ns / NS_PER_SECOND if ns else None


class MassiveDataSource(MarketDataSource):
    """Polls snapshots, or end-of-day closes if the plan has no snapshot access."""

    def __init__(
        self, api_key: str, price_cache: PriceCache, poll_interval: float = 15.0
    ) -> None:
        self._client = RESTClient(api_key=api_key, retries=0)
        self._cache = price_cache
        self._interval = poll_interval
        self._tickers: list[str] = []
        self._task: asyncio.Task | None = None
        self._eod_only = False
        self._closes: dict[str, float] = {}
        self._closes_loaded_on: date | None = None

    async def start(self, tickers: list[str]) -> None:
        self._tickers = list(tickers)
        await self._poll_once()
        self._task = asyncio.create_task(self._poll_loop(), name="massive-poller")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None

    async def add_ticker(self, ticker: str) -> None:
        if ticker not in self._tickers:
            self._tickers.append(ticker)

    async def remove_ticker(self, ticker: str) -> None:
        self._tickers = [t for t in self._tickers if t != ticker]
        self._cache.remove(ticker)

    def get_tickers(self) -> list[str]:
        return list(self._tickers)

    async def _poll_loop(self) -> None:
        while True:
            await asyncio.sleep(self._interval)
            await self._poll_once()

    async def _poll_once(self) -> None:
        """Run one poll. A failure is logged and the next cycle tries again."""
        if not self._tickers:
            return
        try:
            if not self._eod_only:
                await self._poll_snapshots()
            if self._eod_only:
                await self._poll_closes()
        except Exception as e:
            logger.error("Massive poll failed: %s", e)

    async def _poll_snapshots(self) -> None:
        """Fetch all tickers in one call; switch to end-of-day mode if not entitled."""
        try:
            snapshots = await asyncio.to_thread(
                self._client.get_snapshot_all, "stocks", list(self._tickers)
            )
        except BadResponse as e:
            if "NOT_AUTHORIZED" not in str(e):
                raise
            logger.warning("Plan has no snapshot access: using end-of-day prices")
            self._eod_only = True
            return
        for snap in snapshots:
            self._record(snap.ticker, snapshot_price(snap), snapshot_timestamp(snap))

    async def _poll_closes(self) -> None:
        """Load the latest closes once per New York day and publish them."""
        today = datetime.now(NEW_YORK).date()
        if self._closes_loaded_on != today:
            self._closes = await asyncio.to_thread(self._fetch_latest_closes, today)
            self._closes_loaded_on = today
        for ticker in self._tickers:
            close = self._closes.get(ticker)
            if close and self._cache.get_price(ticker) != round(close, 2):
                self._record(ticker, close, None)

    def _fetch_latest_closes(self, today: date) -> dict[str, float]:
        """Closes for the whole market on the most recent day that has data."""
        for days_back in range(1, MAX_LOOKBACK_DAYS + 1):
            bars = self._client.get_grouped_daily_aggs(today - timedelta(days=days_back))
            if bars:
                return {bar.ticker: bar.close for bar in bars}
        return {}

    def _record(self, ticker: str, price: float | None, timestamp: float | None) -> None:
        """Cache a price, unless it is missing or the ticker was removed mid-poll."""
        if price and ticker in self._tickers:
            self._cache.update(ticker=ticker, price=price, timestamp=timestamp)
