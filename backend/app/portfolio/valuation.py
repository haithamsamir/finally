"""Portfolio valuation from DB holdings and cached prices."""

import sqlite3

from app import db
from app.market import PriceCache


def _position_view(pos: dict, price: float | None) -> dict:
    """One position with live price fields (null when no price)."""
    view = {"ticker": pos["ticker"], "quantity": pos["quantity"], "avg_cost": pos["avg_cost"],
            "current_price": price, "market_value": None, "unrealized_pnl": None,
            "pnl_percent": None}
    if price is not None:
        cost = pos["quantity"] * pos["avg_cost"]
        view["market_value"] = round(pos["quantity"] * price, 2)
        view["unrealized_pnl"] = round(pos["quantity"] * price - cost, 2)
        view["pnl_percent"] = round((price / pos["avg_cost"] - 1) * 100, 2)
    return view


def value_portfolio(conn: sqlite3.Connection, cache: PriceCache) -> dict:
    """Cash, positions and totals; unpriced holdings are excluded from totals."""
    cash = db.get_cash(conn)
    positions = [_position_view(p, cache.get_price(p["ticker"])) for p in db.get_positions(conn)]
    priced = [p for p in positions if p["current_price"] is not None]
    return {
        "cash_balance": round(cash, 2),
        "total_value": round(cash + sum(p["market_value"] for p in priced), 2),
        "unrealized_pnl": round(sum(p["unrealized_pnl"] for p in priced), 2),
        "valuation_complete": len(priced) == len(positions),
        "positions": positions,
    }


def record_snapshot(conn: sqlite3.Connection, cache: PriceCache) -> bool:
    """Insert a snapshot unless a holding has no price. Returns whether one was written."""
    portfolio = value_portfolio(conn, cache)
    if not portfolio["valuation_complete"]:
        return False
    db.insert_snapshot(conn, portfolio["total_value"])
    return True
