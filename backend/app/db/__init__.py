"""Database layer: SQLite schema, lazy init and data access."""

from .connection import DEFAULT_TICKERS, connect, get_db_path, init_db, transaction
from .repository import (
    add_to_watchlist,
    delete_position,
    get_cash,
    get_chat_messages,
    get_position,
    get_positions,
    get_snapshots,
    get_watchlist,
    insert_chat_message,
    insert_snapshot,
    insert_trade,
    remove_from_watchlist,
    set_cash,
    upsert_position,
)

__all__ = [
    "DEFAULT_TICKERS", "connect", "get_db_path", "init_db", "transaction",
    "add_to_watchlist", "delete_position", "get_cash", "get_chat_messages", "get_position",
    "get_positions", "get_snapshots", "get_watchlist", "insert_chat_message", "insert_snapshot",
    "insert_trade", "remove_from_watchlist", "set_cash", "upsert_position",
]
