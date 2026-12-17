"""Simple data-access functions for the single default user."""

import json
import sqlite3

from .connection import USER_ID, new_id, now_iso


def get_watchlist(conn: sqlite3.Connection) -> list[str]:
    """Watchlist tickers in the order they were added."""
    rows = conn.execute(
        "SELECT ticker FROM watchlist WHERE user_id = ? ORDER BY added_at, rowid", (USER_ID,)
    )
    return [r["ticker"] for r in rows]


def add_to_watchlist(conn: sqlite3.Connection, ticker: str) -> None:
    """Add a ticker; no-op if already present."""
    conn.execute(
        "INSERT OR IGNORE INTO watchlist (id, user_id, ticker, added_at) VALUES (?, ?, ?, ?)",
        (new_id(), USER_ID, ticker, now_iso()),
    )


def remove_from_watchlist(conn: sqlite3.Connection, ticker: str) -> None:
    """Remove a ticker; no-op if absent."""
    conn.execute("DELETE FROM watchlist WHERE user_id = ? AND ticker = ?", (USER_ID, ticker))


def get_cash(conn: sqlite3.Connection) -> float:
    """Current cash balance."""
    row = conn.execute("SELECT cash_balance FROM users_profile WHERE id = ?", (USER_ID,)).fetchone()
    return row["cash_balance"]


def set_cash(conn: sqlite3.Connection, amount: float) -> None:
    """Overwrite the cash balance."""
    conn.execute("UPDATE users_profile SET cash_balance = ? WHERE id = ?", (amount, USER_ID))


def get_positions(conn: sqlite3.Connection) -> list[dict]:
    """All open positions, ordered by ticker."""
    rows = conn.execute(
        "SELECT ticker, quantity, avg_cost, updated_at FROM positions WHERE user_id = ? ORDER BY ticker",
        (USER_ID,),
    )
    return [dict(r) for r in rows]


def get_position(conn: sqlite3.Connection, ticker: str) -> dict | None:
    """One position, or None if not held."""
    row = conn.execute(
        "SELECT ticker, quantity, avg_cost, updated_at FROM positions WHERE user_id = ? AND ticker = ?",
        (USER_ID, ticker),
    ).fetchone()
    return dict(row) if row else None


def upsert_position(conn: sqlite3.Connection, ticker: str, quantity: float, avg_cost: float) -> None:
    """Insert or replace the quantity and average cost of a position."""
    conn.execute(
        """INSERT INTO positions (id, user_id, ticker, quantity, avg_cost, updated_at)
           VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT (user_id, ticker) DO UPDATE SET
             quantity = excluded.quantity, avg_cost = excluded.avg_cost, updated_at = excluded.updated_at""",
        (new_id(), USER_ID, ticker, quantity, avg_cost, now_iso()),
    )


def delete_position(conn: sqlite3.Connection, ticker: str) -> None:
    """Delete a position row."""
    conn.execute("DELETE FROM positions WHERE user_id = ? AND ticker = ?", (USER_ID, ticker))


def insert_trade(conn: sqlite3.Connection, ticker: str, side: str, quantity: float, price: float) -> dict:
    """Append a trade to the log and return it."""
    trade = {"id": new_id(), "ticker": ticker, "side": side, "quantity": quantity,
             "price": price, "executed_at": now_iso()}
    conn.execute(
        "INSERT INTO trades (id, user_id, ticker, side, quantity, price, executed_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (trade["id"], USER_ID, ticker, side, quantity, price, trade["executed_at"]),
    )
    return trade


def insert_snapshot(conn: sqlite3.Connection, total_value: float) -> None:
    """Record a portfolio value snapshot."""
    conn.execute(
        "INSERT INTO portfolio_snapshots (id, user_id, total_value, recorded_at) VALUES (?, ?, ?, ?)",
        (new_id(), USER_ID, total_value, now_iso()),
    )


def get_snapshots(conn: sqlite3.Connection) -> list[dict]:
    """All snapshots, oldest first."""
    rows = conn.execute(
        "SELECT total_value, recorded_at FROM portfolio_snapshots WHERE user_id = ? ORDER BY recorded_at, rowid",
        (USER_ID,),
    )
    return [dict(r) for r in rows]


def insert_chat_message(conn: sqlite3.Connection, role: str, content: str,
                        actions: list | None = None) -> dict:
    """Store a chat message; actions is serialized as JSON."""
    msg = {"id": new_id(), "role": role, "content": content, "actions": actions,
           "created_at": now_iso()}
    conn.execute(
        "INSERT INTO chat_messages (id, user_id, role, content, actions, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (msg["id"], USER_ID, role, content,
         None if actions is None else json.dumps(actions), msg["created_at"]),
    )
    return msg


def get_chat_messages(conn: sqlite3.Connection, limit: int = 50) -> list[dict]:
    """The last `limit` messages, oldest first, with actions parsed."""
    rows = conn.execute(
        """SELECT id, role, content, actions, created_at FROM chat_messages
           WHERE user_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?""",
        (USER_ID, limit),
    ).fetchall()
    msgs = [dict(r) for r in reversed(rows)]
    for m in msgs:
        m["actions"] = None if m["actions"] is None else json.loads(m["actions"])
    return msgs
