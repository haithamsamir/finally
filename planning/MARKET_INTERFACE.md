# Market Data Interface

The single Python API for stock prices in FinAlly. It uses Massive when `MASSIVE_API_KEY` is set and the simulator otherwise.

Related: [MASSIVE_API.md](MASSIVE_API.md), [MARKET_SIMULATOR.md](MARKET_SIMULATOR.md).

## Status

Implemented in `backend/app/market/`. `massive_client.py` was rewritten on 2026-12-12 to fix the problems in section 6. It has been tested against a local stub, not yet with a real key.

## 1. Design

```
create_market_data_source(cache)
        │
        ├── MASSIVE_API_KEY set ──→ MassiveDataSource ──┐
        │                                               ├──→ PriceCache ──→ SSE stream
        └── otherwise ────────────→ SimulatorDataSource ┘               ──→ portfolio, trades
```

- **Sources write, everyone else reads.** A source pushes prices into the cache on its own schedule. No other code asks a source for a price.
- **One choice, in one place.** Only the factory knows which source is running.
- **A missing price is normal.** `get_price()` returns `None` until a ticker has been priced.

| File | Contents |
|---|---|
| `models.py` | `PriceUpdate` |
| `cache.py` | `PriceCache` |
| `interface.py` | `MarketDataSource` |
| `factory.py` | `create_market_data_source` |
| `massive_client.py` | `MassiveDataSource` |
| `simulator.py`, `seed_prices.py` | `GBMSimulator`, `SimulatorDataSource`, parameters |
| `stream.py` | `create_stream_router` (SSE) |

## 2. Usage

```python
from app.market import PriceCache, create_market_data_source

cache = PriceCache()
source = create_market_data_source(cache)

await source.start(["AAPL", "MSFT"])   # watchlist plus held tickers
await source.add_ticker("PYPL")
await source.remove_ticker("MSFT")

cache.get_price("AAPL")                # float, or None if not priced yet
cache.get_all()                        # dict[str, PriceUpdate]

await source.stop()
```

Load `.env` before calling the factory, because it reads the environment when called. Create and stop the source in the FastAPI lifespan.

## 3. The interface

```python
class MarketDataSource(ABC):
    @abstractmethod
    async def start(self, tickers: list[str]) -> None:
        """Begin updating the cache. Call once."""

    @abstractmethod
    async def stop(self) -> None:
        """Stop updating. Safe to call twice."""

    @abstractmethod
    async def add_ticker(self, ticker: str) -> None:
        """Track a ticker. No-op if already tracked."""

    @abstractmethod
    async def remove_ticker(self, ticker: str) -> None:
        """Stop tracking a ticker and drop it from the cache."""

    @abstractmethod
    def get_tickers(self) -> list[str]:
        """The tickers being tracked."""
```

Rules for both implementations:

- Callers pass uppercase, validated tickers. The API layer does this (PLAN §8).
- After `remove_ticker()` the ticker must not reappear in the cache, even if a poll was in flight.
- A failed update is logged and the next cycle tries again. It never stops the background task.
- Callers decide *when* to track a ticker: the union of watchlist and held tickers (PLAN §6).

| | Simulator | Massive, Starter+ | Massive, Basic (free) |
|---|---|---|---|
| Update interval | 0.5 s | 15 s | Once a day |
| Price | Simulated | 15-min delayed; real-time on Advanced | Latest close |
| New ticker priced | Immediately | Next poll | Next poll |
| Unknown ticker | Random price | Never priced | Never priced |

### PriceUpdate and PriceCache

`PriceUpdate` is a frozen dataclass: `ticker`, `price`, `previous_price`, `timestamp` (Unix **seconds**), with derived `change`, `change_percent` and `direction`. These compare with the previous *update*, not the previous close. `to_dict()` gives the SSE payload in PLAN §6.

```python
class PriceCache:
    def update(self, ticker: str, price: float, timestamp: float | None = None) -> PriceUpdate: ...
    def get(self, ticker: str) -> PriceUpdate | None: ...
    def get_price(self, ticker: str) -> float | None: ...
    def get_all(self) -> dict[str, PriceUpdate]: ...
    def remove(self, ticker: str) -> None: ...

    @property
    def version(self) -> int: ...
```

`update()` rounds to cents and fills in `previous_price`. `version` rises on every update, and the SSE stream uses it to skip cycles with nothing new.

## 4. Selecting the source

```python
def create_market_data_source(price_cache: PriceCache) -> MarketDataSource:
    api_key = os.environ.get("MASSIVE_API_KEY", "").strip()
    if api_key:
        return MassiveDataSource(api_key=api_key, price_cache=price_cache)
    return SimulatorDataSource(price_cache=price_cache)
```

There is no fallback from Massive to the simulator: someone who set a key must never be shown invented prices as if they were real.

## 5. MassiveDataSource

Each cycle makes one snapshot call for all tickers. If Massive answers `NOT_AUTHORIZED`, the plan has no snapshots, so the source switches to end-of-day closes for the rest of the run. Then a free key shows real but static prices instead of an empty terminal.

```python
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
```

Why it is written this way:

- **`"stocks"` string and `sip_timestamp`**: see MASSIVE_API.md §5. Both were wrong in the first version.
- **`retries=0`**: the client's own retries turn one rate-limited call into four. The poll loop is the retry.
- **`asyncio.to_thread`**: the client is synchronous and would block the event loop.
- **Ticker check in `_record`**: a ticker can be removed while a poll is running; without the check it returns to the cache for good.
- **No poll when there are no tickers**: an empty ticker list means the whole market to Massive.
- **Four-day lookback**: a free key spends at most five calls at startup (one snapshot, four closes), exactly its per-minute limit. It covers a three-day weekend.
- **Closes loaded once per New York day**: if yesterday's are not published yet at that moment, the previous day's are used until tomorrow or a restart.

## 6. What was wrong in the first version

Shown by running the original `massive_client.py` with the real 2.2.0 client against a local stub that returns the documented responses. The cache stayed **empty in every case**.

| # | Problem | Evidence |
|---|---|---|
| 1 | The enum argument builds a wrong URL | Requested `/v2/snapshot/locale/global/markets/SnapshotMarketType.STOCKS/tickers` |
| 2 | Reads `last_trade.timestamp`, which does not exist | `'LastTrade' object has no attribute 'timestamp'`; the snapshot is skipped |
| 3 | Treats the trade time as milliseconds; it is nanoseconds | MASSIVE_API.md §7 |
| 4 | Requires `last_trade`, which Starter does not return | `'NoneType' object has no attribute 'price'` |
| 5 | The free plan has no snapshots at all | Documented; returns 403 |
| 6 | A ticker removed during a poll can return to the cache | By reading the code |

The original tests passed because they replaced the snapshots with `MagicMock`, which accepts any attribute name. **Tests must build their data with the client's own parser**, so a wrong name fails:

```python
from massive.rest.models import TickerSnapshot

from app.market.massive_client import snapshot_price, snapshot_timestamp


def test_reads_real_snapshot_fields():
    snap = TickerSnapshot.from_dict(
        {"ticker": "AAPL", "lastTrade": {"p": 120.47, "t": 1605195918306274000}}
    )
    assert snapshot_price(snap) == 120.47
    assert int(snapshot_timestamp(snap)) == 1605195918


def test_uses_minute_bar_without_trades():
    snap = TickerSnapshot.from_dict({"ticker": "AAPL", "min": {"c": 120.42}})
    assert snapshot_price(snap) == 120.42
```

## 7. Next step

Try it once with a real key (checks in MASSIVE_API.md §9).
