# Massive API (formerly Polygon.io)

How to retrieve real-time and end-of-day US stock prices for multiple tickers.

Researched 2026-12-12 from the official docs and the source of the `massive` Python client **2.2.0** (the version in `backend/uv.lock`). The client examples were run against a local stub serving the documented response shapes, **not against the live API** (no key was used). Points that still need a live check are listed at the end.

Related: [MARKET_INTERFACE.md](MARKET_INTERFACE.md) (how we use this API), [MARKET_SIMULATOR.md](MARKET_SIMULATOR.md) (the alternative). This replaces `archive/MASSIVE_API.md`, which has wrong field names and timestamp units.

## 1. Key facts

- **The free plan has no live prices.** Basic includes end-of-day data only; snapshots need Starter or above.
- **Real-time needs Advanced** ($199/month). Starter and Developer are 15 minutes delayed.
- **One call can cover every ticker**, both for current prices (full market snapshot) and for closes (daily market summary).
- **Timestamp units vary**: trades, quotes and `updated` are nanoseconds; bars are milliseconds.

## 2. Plans

Individual stocks plans, from [massive.com/stocks](https://massive.com/stocks):

| Plan | Price/month | Recency | History | REST calls | Snapshots | Trades | Quotes | WebSockets |
|---|---|---|---|---|---|---|---|---|
| Basic | $0 | End of day | 2 years | 5/min | No | No | No | No |
| Starter | $29 | 15-min delayed | 5 years | Unlimited | Yes | No | No | Yes |
| Developer | $79 | 15-min delayed | 10 years | Unlimited | Yes | Yes | No | Yes |
| Advanced | $199 | Real-time | 20+ years | Unlimited | Yes | Yes | Yes | Yes |

Limits are per asset class, not per key, so extra keys do not raise them.

## 3. Setup and authentication

Base URL: `https://api.massive.com`. Polygon.io was renamed on 30 October 2025. Existing keys still work, but `api.polygon.io` is being phased out, so do not use it.

```bash
cd backend
uv add massive
curl -H "Authorization: Bearer $MASSIVE_API_KEY" \
  "https://api.massive.com/v2/aggs/ticker/AAPL/prev"
```

A `?apiKey=...` query parameter also works, but the header keeps the key out of URLs and logs.

```python
import os

from massive import RESTClient

client = RESTClient(api_key=os.environ["MASSIVE_API_KEY"])
```

- Pass the key explicitly. The client's default reads the environment once, at import time, so it misses a `.env` loaded later.
- The client is synchronous. In async code, call it through `asyncio.to_thread`.
- `get_*` methods return a list; `list_*` methods return an iterator that follows pagination.

## 4. Choosing an endpoint

| Need | Endpoint | Client method | Tickers per call | Minimum plan |
|---|---|---|---|---|
| **Current prices, many tickers** | `GET /v2/snapshot/locale/us/markets/stocks/tickers` | `get_snapshot_all` | Any (no documented cap) | Starter |
| Current prices, mixed assets | `GET /v3/snapshot` | `list_universal_snapshots` | 250 | Starter |
| Latest trade | `GET /v2/last/trade/{ticker}` | `get_last_trade` | 1 | Developer |
| **Closes for one day, many tickers** | `GET /v2/aggs/grouped/locale/us/market/stocks/{date}` | `get_grouped_daily_aggs` | Whole market | Basic |
| Previous close | `GET /v2/aggs/ticker/{ticker}/prev` | `get_previous_close_agg` | 1 | Basic |
| One day, with pre/after-market | `GET /v1/open-close/{ticker}/{date}` | `get_daily_open_close_agg` | 1 | Basic |
| Historical bars | `GET /v2/aggs/ticker/{ticker}/range/{multiplier}/{timespan}/{from}/{to}` | `list_aggs` | 1 | Basic |

FinAlly uses the two in bold.

## 5. Current prices: full market snapshot

[Docs](https://massive.com/docs/rest/stocks/snapshots/full-market-snapshot)

| Parameter | Meaning |
|---|---|
| `tickers` | Comma-separated, case-sensitive. **Empty returns the whole market (10,000+)** |
| `include_otc` | Default `false` |

```python
snapshots = client.get_snapshot_all("stocks", ["AAPL", "MSFT", "TSLA"])

for snap in snapshots:
    print(snap.ticker, snap.min.close, snap.todays_change_percent)
```

> **Pass the string `"stocks"`, not `SnapshotMarketType.STOCKS`.** In client 2.2.0 the enum is formatted straight into the URL, producing `/v2/snapshot/locale/global/markets/SnapshotMarketType.STOCKS/tickers`.

Response (abridged):

```json
{
  "status": "OK",
  "count": 1,
  "tickers": [
    {
      "ticker": "AAPL",
      "day": {"o": 119.62, "h": 120.53, "l": 118.81, "c": 120.4229, "v": 28727868, "vw": 119.725},
      "min": {"o": 120.435, "h": 120.468, "l": 120.37, "c": 120.4201, "v": 270796, "t": 1684428720000},
      "prevDay": {"o": 117.19, "h": 119.63, "l": 116.44, "c": 119.49, "v": 110597265, "vw": 118.4998},
      "lastTrade": {"p": 120.47, "s": 236, "t": 1605195918306274000, "x": 10},
      "lastQuote": {"p": 120.46, "s": 8, "P": 120.47, "S": 4, "t": 1605195918507251700},
      "todaysChange": 0.98,
      "todaysChangePerc": 0.82,
      "updated": 1605195918306274000
    }
  ]
}
```

| JSON | Client attribute | Notes |
|---|---|---|
| `lastTrade.p` | `snap.last_trade.price` | **`last_trade` is `None` unless the plan includes trades** |
| `lastTrade.t` | `snap.last_trade.sip_timestamp` | Nanoseconds. There is no `.timestamp` attribute |
| `min.c`, `min.t` | `snap.min.close`, `snap.min.timestamp` | Milliseconds |
| `day.c` | `snap.day.close` | Today so far |
| `prevDay.c` | `snap.prev_day.close` | Previous close. It is not on `day` |
| `todaysChangePerc` | `snap.todays_change_percent` | Relative to the previous close |
| `updated` | `snap.updated` | Nanoseconds |

The price to use depends on the plan and time of day, so take the first one present: last trade, minute bar, day bar, previous close.

```python
def snapshot_price(snap):
    candidates = (
        snap.last_trade and snap.last_trade.price,
        snap.min and snap.min.close,
        snap.day and snap.day.close,
        snap.prev_day and snap.prev_day.close,
    )
    return next((price for price in candidates if price), None)
```

**Daily reset:** since 6 December 2026, snapshots are cleared each day before the overnight session opens at 9:00 PM ET, then refill as trades arrive. Until then a ticker may be missing or have empty bars. (The client's docstring still says midnight; that is out of date.)

### Alternative: unified snapshot

[Docs](https://massive.com/docs/rest/stocks/snapshots/unified-snapshot). Use it for mixed asset classes or to get an explicit error per unknown ticker. Set `limit`, which defaults to 10.

```python
results = client.list_universal_snapshots(ticker_any_of=["AAPL", "NOPE"], limit=250)

for item in results:
    if item.error:
        print(item.ticker, item.error)
    else:
        print(item.ticker, item.session.close, item.market_status)
```

More than 250 tickers returns HTTP 400.

## 6. End-of-day prices

### Many tickers: daily market summary

[Docs](https://massive.com/docs/rest/stocks/aggregates/daily-market-summary). One call returns every US stock for a date, which makes it the right choice on the free plan: ten tickers through `/prev` would take ten calls, over the 5/min limit.

```python
wanted = {"AAPL", "MSFT", "TSLA"}
bars = client.get_grouped_daily_aggs("2026-12-11")
closes = {bar.ticker: bar.close for bar in bars if bar.ticker in wanted}
```

Response shape (illustrative values):

```json
{
  "status": "OK",
  "adjusted": true,
  "resultsCount": 1,
  "results": [
    {"T": "AAPL", "o": 117.19, "h": 119.63, "l": 116.44, "c": 119.49, "v": 110597265, "vw": 118.4998, "n": 762000, "t": 1605042000000}
  ]
}
```

A weekend or holiday has no bars, and the client then returns `[]`. Step back a day at a time:

```python
from datetime import date, timedelta


def latest_closes(client, today: date) -> dict[str, float]:
    """Closes for the most recent day with data."""
    for days_back in range(1, 5):
        bars = client.get_grouped_daily_aggs(today - timedelta(days=days_back))
        if bars:
            return {bar.ticker: bar.close for bar in bars}
    return {}
```

### One ticker: previous close

[Docs](https://massive.com/docs/rest/stocks/aggregates/previous-day-bar). The type hint says a single object, but the client returns a list.

```python
[prev] = client.get_previous_close_agg("AAPL")
print(prev.close)
```

### One ticker: a specific day

[Docs](https://massive.com/docs/rest/stocks/aggregates/daily-ticker-summary)

```python
day = client.get_daily_open_close_agg("AAPL", "2026-12-11")
print(day.open, day.close, day.pre_market, day.after_hours)
```

### One ticker: historical bars

[Docs](https://massive.com/docs/rest/stocks/aggregates/custom-bars)

```python
bars = client.list_aggs("AAPL", 1, "day", "2026-11-01", "2026-12-11", limit=50000)

for bar in bars:
    print(bar.timestamp, bar.open, bar.high, bar.low, bar.close, bar.volume)
```

`limit` defaults to 5,000 (maximum 50,000) and counts the underlying base bars, not the bars returned. Since 7 December 2026 a daily bar's timestamp is 9:00 PM ET **on the evening before** its date, so do not derive the trading day by converting it to a New York date.

All of these are split-adjusted by default; pass `adjusted=False` for raw prices.

## 7. Timestamps

| Source | Unit | To Unix seconds |
|---|---|---|
| `last_trade.sip_timestamp`, `last_quote.sip_timestamp`, `snap.updated` | ns | `/ 1_000_000_000` |
| `snap.min.timestamp`, all aggregate bars | ms | `/ 1_000` |

The snapshot page does not state its units; these follow from the digit counts in its samples. The last-trade page states nanoseconds explicitly.

## 8. Errors and rate limits

| Status | Meaning | What the client does |
|---|---|---|
| 401 | Missing or invalid key | Raises `BadResponse` |
| 403 | `NOT_AUTHORIZED`: the plan lacks this endpoint or timeframe | Raises `BadResponse` |
| 429 | Over the rate limit | Retries 3 times, then raises urllib3's `MaxRetryError` |
| 5xx | Server error | Same as 429 |

`BadResponse` holds only the response body, not the status code:

```python
from massive.exceptions import BadResponse

try:
    client.get_snapshot_all("stocks", ["AAPL"])
except BadResponse as e:
    if "NOT_AUTHORIZED" in str(e):
        print("This plan does not include snapshots")
```

The default retries happen within about a second, so one rate-limited request becomes four. When polling on a timer use `RESTClient(api_key=..., retries=0)` and let the next cycle be the retry.

## 9. To verify with a real key

1. The exact 403 body for snapshots on a Basic key. The docs give `"status":"NOT_AUTHORIZED"` for a timeframe error; we assume the same status for a missing endpoint.
2. When a day's closes become available on Basic.
3. What `min` and `day` contain just after the 9:00 PM ET reset (absent or zero).

## Sources

- [Full market snapshot](https://massive.com/docs/rest/stocks/snapshots/full-market-snapshot), [unified snapshot](https://massive.com/docs/rest/stocks/snapshots/unified-snapshot), [last trade](https://massive.com/docs/rest/stocks/trades-quotes/last-trade)
- [Daily market summary](https://massive.com/docs/rest/stocks/aggregates/daily-market-summary), [previous day bar](https://massive.com/docs/rest/stocks/aggregates/previous-day-bar), [daily ticker summary](https://massive.com/docs/rest/stocks/aggregates/daily-ticker-summary), [custom bars](https://massive.com/docs/rest/stocks/aggregates/custom-bars)
- [Stocks plans](https://massive.com/stocks), [REST quickstart](https://massive.com/docs/rest/quickstart), [request limits](https://massive.com/knowledge-base/article/what-is-the-request-limit-for-massives-restful-apis), [snapshot ticker limits](https://massive.com/knowledge-base/article/what-is-the-max-number-of-tickers-i-can-pass-through-polygons-snapshot)
- [Polygon.io is now Massive](https://massive.com/blog/polygon-is-now-massive)
- [`massive` 2.2.0 on PyPI](https://pypi.org/project/massive/2.2.0/)
