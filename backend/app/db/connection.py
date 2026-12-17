"""SQLite connection, path resolution, schema init and transactions."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

BACKEND_DIR = Path(__file__).resolve().parents[2]
SCHEMA_PATH = Path(__file__).with_name("schema.sql")
USER_ID = "default"
DEFAULT_TICKERS = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA", "NVDA", "META", "JPM", "V", "NFLX"]


def now_iso() -> str:
    """Current UTC time as an ISO string ending in Z."""
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def new_id() -> str:
    """New UUID string for a primary key."""
    return str(uuid4())


def get_db_path() -> str:
    """DB_PATH from env, or ../db/finally.db relative to backend/ when absent or blank."""
    return os.environ.get("DB_PATH") or str(BACKEND_DIR.parent / "db" / "finally.db")


def connect(path: str | None = None) -> sqlite3.Connection:
    """Open an autocommit connection with Row factory, creating the parent directory."""
    path = path or get_db_path()
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection):
    """Run the block in a BEGIN IMMEDIATE write transaction."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def init_db(conn: sqlite3.Connection) -> None:
    """Create missing tables; seed the default user and watchlist only if no user exists."""
    conn.executescript(SCHEMA_PATH.read_text())
    if conn.execute("SELECT 1 FROM users_profile").fetchone():
        return
    with transaction(conn):
        conn.execute(
            "INSERT INTO users_profile (id, cash_balance, created_at) VALUES (?, 10000.0, ?)",
            (USER_ID, now_iso()),
        )
        for ticker in DEFAULT_TICKERS:
            conn.execute(
                "INSERT INTO watchlist (id, user_id, ticker, added_at) VALUES (?, ?, ?, ?)",
                (new_id(), USER_ID, ticker, now_iso()),
            )
