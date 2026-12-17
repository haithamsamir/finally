"""Trade execution and watchlist changes shared by the REST API and the chat assistant."""

import re
from contextlib import closing
from dataclasses import dataclass

from app import db
from app.market import MarketDataSource, PriceCache

from .valuation import record_snapshot, value_portfolio

TICKER_RE = re.compile(r"^[A-Z]{1,5}$")


class TradeError(ValueError):
    """A trade or watchlist change rejected with a user-facing message."""


@dataclass
class Context:
    """Runtime dependencies, set once at startup."""

    db_path: str
    cache: PriceCache
    source: MarketDataSource


_ctx: Context | None = None


def init(db_path: str, cache: PriceCache, source: MarketDataSource) -> None:
    """Install the runtime dependencies used by every function here."""
    global _ctx
    _ctx = Context(db_path, cache, source)


def connect():
    """New connection to the app database, closed on exiting a with block."""
    return closing(db.connect(_ctx.db_path))


def tracked_tickers() -> list[str]:
    """Union of watchlist and held tickers."""
    with connect() as conn:
        held = [p["ticker"] for p in db.get_positions(conn)]
        return sorted(set(db.get_watchlist(conn)) | set(held))


def normalize_ticker(ticker: str) -> str:
    """Uppercase and validate a ticker symbol."""
    ticker = str(ticker).strip().upper()
    if not TICKER_RE.match(ticker):
        raise TradeError("Invalid ticker")
    return ticker


def get_portfolio() -> dict:
    """Current portfolio valuation."""
    with connect() as conn:
        return value_portfolio(conn, _ctx.cache)


def get_history() -> list[dict]:
    """Portfolio value snapshots, oldest first."""
    with connect() as conn:
        return db.get_snapshots(conn)


def get_watchlist() -> list[dict]:
    """Watchlist tickers with their latest price (None if unknown)."""
    with connect() as conn:
        return [{"ticker": t, "price": _ctx.cache.get_price(t)} for t in db.get_watchlist(conn)]


def snapshot() -> bool:
    """Record a portfolio snapshot if every holding is priced."""
    with connect() as conn:
        return record_snapshot(conn, _ctx.cache)


async def add_to_watchlist(ticker: str) -> str:
    """Add a ticker to the watchlist and start tracking it."""
    ticker = normalize_ticker(ticker)
    with connect() as conn:
        db.add_to_watchlist(conn, ticker)
    await _ctx.source.add_ticker(ticker)
    return ticker


async def remove_from_watchlist(ticker: str) -> str:
    """Remove a ticker from the watchlist; keep tracking it if held."""
    ticker = normalize_ticker(ticker)
    with connect() as conn:
        db.remove_from_watchlist(conn, ticker)
        held = db.get_position(conn, ticker) is not None
    if not held:
        await _ctx.source.remove_ticker(ticker)
    return ticker


async def execute_trade(ticker: str, quantity: float, side: str) -> dict:
    """Execute a market order at the cached price; raises TradeError on rejection."""
    if side not in ("buy", "sell"):
        raise TradeError("Side must be 'buy' or 'sell'")
    quantity = round(float(quantity), 4)
    if quantity <= 0:
        raise TradeError("Quantity must be greater than 0")
    ticker = normalize_ticker(ticker)
    if side == "buy":
        await add_to_watchlist(ticker)
    with connect() as conn:
        with db.transaction(conn):
            trade = _apply_trade(conn, ticker, quantity, side)
        if side == "sell" and db.get_position(conn, ticker) is None:
            if ticker not in db.get_watchlist(conn):
                await _ctx.source.remove_ticker(ticker)
    return trade


def _apply_trade(conn, ticker: str, quantity: float, side: str) -> dict:
    """Checks and writes for one trade; must run inside a write transaction."""
    price = _ctx.cache.get_price(ticker)
    if price is None:
        raise TradeError(f"No price available for {ticker}")
    cash = db.get_cash(conn)
    pos = db.get_position(conn, ticker)
    held = pos["quantity"] if pos else 0.0
    cost = quantity * price
    if side == "buy":
        if cash < cost:
            raise TradeError(f"Insufficient cash: need ${cost:,.2f}, have ${cash:,.2f}")
        new_qty = round(held + quantity, 4)
        avg = (held * pos["avg_cost"] + cost) / new_qty if pos else price
        db.set_cash(conn, cash - cost)
        db.upsert_position(conn, ticker, new_qty, avg)
    else:
        if quantity > held:
            raise TradeError(f"Insufficient shares: want {quantity:g}, have {held:g} {ticker}")
        new_qty = round(held - quantity, 4)
        db.set_cash(conn, cash + cost)
        if new_qty == 0:
            db.delete_position(conn, ticker)
        else:
            db.upsert_position(conn, ticker, new_qty, pos["avg_cost"])
    trade = db.insert_trade(conn, ticker, side, quantity, price)
    record_snapshot(conn, _ctx.cache)
    return trade
