# Market Simulator

The approach and code structure for simulating stock prices when `MASSIVE_API_KEY` is not set.

Related: [MARKET_INTERFACE.md](MARKET_INTERFACE.md) (the contract it implements), [MASSIVE_API.md](MASSIVE_API.md) (the real alternative).

## Status

Implemented and working in `backend/app/market/simulator.py` and `seed_prices.py`. This document describes that code. The figures in section 6 were measured by running it. One tuning change is suggested there.

## 1. Goals

- Prices that move every 500 ms, so the terminal looks alive.
- Believable behaviour: volatile stocks move more, and tech stocks move together.
- An occasional dramatic jump.
- No network, files or API key.

It is not meant for forecasting or backtesting. It ignores market hours, volume, spreads and dividends.

## 2. Price model

Geometric Brownian motion (GBM), the standard simple model for stock prices. Moves are proportional to the price, so a price never goes negative.

```
S(t+dt) = S(t) × exp( (μ − σ²/2)·dt + σ·√dt·Z )
```

| Symbol | Meaning |
|---|---|
| `S` | Price |
| `μ` (mu) | Annual drift, e.g. 0.05 |
| `σ` (sigma) | Annual volatility, e.g. 0.22 |
| `dt` | Time step as a fraction of a trading year |
| `Z` | Standard normal random number |

One tick is 0.5 s of a trading year of 252 days × 6.5 hours = 5,896,800 s, so `dt ≈ 8.48e-8`. One simulated second is one second of trading, around the clock.

At this scale the drift is invisible; volatility is what the user sees. A typical (one standard deviation) tick:

| Ticker | Price | σ | Typical tick |
|---|---|---|---|
| V | $280 | 0.17 | 1.4¢ |
| AAPL | $190 | 0.22 | 1.2¢ |
| TSLA | $250 | 0.50 | 3.6¢ |
| NVDA | $800 | 0.40 | 9.3¢ |

The simulator keeps full precision internally and rounds only its output. Rounding the stored price would swallow sub-cent moves and cheap stocks would freeze.

## 3. Correlated moves

Each pair of tickers has a correlation:

| Pair | Correlation |
|---|---|
| Both tech (AAPL, GOOGL, MSFT, AMZN, META, NVDA, NFLX) | 0.6 |
| Both finance (JPM, V) | 0.5 |
| Anything else, including TSLA and unknown tickers | 0.3 |

These form a matrix `C`. Its Cholesky factor `L` (where `L·Lᵀ = C`) turns independent random numbers into correlated ones:

```python
z = cholesky @ np.random.standard_normal(n)
```

The factor is recomputed only when a ticker is added or removed. This group structure always gives a valid (positive definite) matrix, so adding any number of unknown tickers is safe.

## 4. Random events

On each tick, each ticker has a small chance (`event_probability`, default 0.001) of an instant jump of 2–5%, up or down with equal chance:

```python
if random.random() < self._event_prob:
    shock = random.uniform(0.02, 0.05) * random.choice([-1, 1])
    self._prices[ticker] *= 1 + shock
```

Events are independent for each ticker and permanent: the price carries on from its new level.

## 5. Code structure

```
seed_prices.py        data only: starting prices, μ/σ per ticker, correlation groups
simulator.py
├── GBMSimulator          the maths: synchronous, no cache, no asyncio
└── SimulatorDataSource   the MarketDataSource: runs the loop, writes to the cache
```

Keeping the maths separate means it can be tested by calling `step()` in a plain loop.

### seed_prices.py

```python
SEED_PRICES = {"AAPL": 190.00, "GOOGL": 175.00, "MSFT": 420.00, ...}
TICKER_PARAMS = {"AAPL": {"sigma": 0.22, "mu": 0.05}, "TSLA": {"sigma": 0.50, "mu": 0.03}, ...}
DEFAULT_PARAMS = {"sigma": 0.25, "mu": 0.05}
```

A ticker not listed starts at a random price between $50 and $300 with `DEFAULT_PARAMS`. That price is chosen again whenever the ticker is re-added.

### GBMSimulator

```python
class GBMSimulator:
    def __init__(self, tickers, dt=DEFAULT_DT, event_probability=0.001): ...
    def step(self) -> dict[str, float]: ...
    def add_ticker(self, ticker: str) -> None: ...
    def remove_ticker(self, ticker: str) -> None: ...
    def get_price(self, ticker: str) -> float | None: ...
    def get_tickers(self) -> list[str]: ...
```

The core of `step()`:

```python
for i, ticker in enumerate(self._tickers):
    mu, sigma = self._params[ticker]["mu"], self._params[ticker]["sigma"]
    drift = (mu - 0.5 * sigma**2) * self._dt
    diffusion = sigma * math.sqrt(self._dt) * z[i]
    self._prices[ticker] *= math.exp(drift + diffusion)
    # random event, as in section 4
    result[ticker] = round(self._prices[ticker], 2)
```

### SimulatorDataSource

| Method | Behaviour |
|---|---|
| `start(tickers)` | Creates the simulator, puts starting prices in the cache, starts the loop |
| `add_ticker(ticker)` | Adds it and caches its price at once, so it can be traded immediately |
| `remove_ticker(ticker)` | Removes it from the simulator and the cache |
| `stop()` | Cancels the loop |

```python
async def _run_loop(self) -> None:
    while True:
        try:
            for ticker, price in self._sim.step().items():
                self._cache.update(ticker=ticker, price=price)
        except Exception:
            logger.exception("Simulator step failed")
        await asyncio.sleep(self._interval)
```

`step()` is fast enough to run directly on the event loop (about 7 µs for ten tickers in our run). Everything runs on one thread, so no locking is needed around the simulator.

State lives in memory, so prices return to their seeds on restart while positions persist in SQLite. P&L will therefore jump after a restart. That is acceptable for a demo.

## 6. Measured behaviour

With events off, one hour (7,200 ticks) of the ten default tickers reproduces the configuration:

| Check | Configured | Measured |
|---|---|---|
| AAPL volatility | 0.22 | 0.222 |
| TSLA volatility | 0.50 | 0.501 |
| AAPL/MSFT correlation | 0.6 | 0.59 |
| JPM/V correlation | 0.5 | 0.51 |
| AAPL/JPM correlation | 0.3 | 0.31 |

### Events dominate over time

At the default probability each ticker has about seven events an hour, which outweigh everything else. From 12 simulated hours per setting:

| `event_probability` | Event somewhere (10 tickers) | Typical hourly move | Largest seen |
|---|---|---|---|
| 0 | Never | 0.9% | 3% |
| 0.0001 | About every 8 minutes | 3% | 12% |
| **0.001 (current)** | About every 50 seconds | **11%** | **28%** |

The default suits a demo of a few minutes. Left running for hours, prices wander far from their seeds, and the events hide both the correlations and the differences in volatility between tickers.

**Suggestion:** lower the default to `0.0001` if sessions are expected to run longer than a few minutes. It is one constructor default in each class. This is a matter of taste, not a bug.

## 7. Testing

Existing tests: `backend/tests/market/test_simulator.py` and `test_simulator_source.py`. They cover positive prices, adding and removing tickers, correlations and the background loop.

To test statistics, set `event_probability=0` and seed NumPy:

```python
import math

import numpy as np

from app.market.simulator import GBMSimulator


def test_volatility_matches_configuration():
    np.random.seed(1)
    sim = GBMSimulator(["AAPL"], event_probability=0)
    prices = []
    for _ in range(7200):
        sim.step()
        prices.append(sim.get_price("AAPL"))
    returns = np.diff(np.log(prices))
    assert abs(returns.std() / math.sqrt(sim.DEFAULT_DT) - 0.22) < 0.01
```

To watch it run:

```bash
cd backend
uv run market_data_demo.py
```
