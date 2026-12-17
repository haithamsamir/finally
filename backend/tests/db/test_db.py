"""Tests for the database layer."""

from pathlib import Path

import pytest

from app import db


@pytest.fixture
def conn(tmp_path):
    c = db.connect(str(tmp_path / "t.db"))
    db.init_db(c)
    yield c
    c.close()


def test_db_path_default_and_blank(monkeypatch):
    monkeypatch.setenv("DB_PATH", "")
    p = Path(db.get_db_path())
    assert p.name == "finally.db" and p.parent.name == "db"
    assert p.parent.parent == Path(__file__).resolve().parents[3]


def test_db_path_env(monkeypatch):
    monkeypatch.setenv("DB_PATH", "/x/y.db")
    assert db.get_db_path() == "/x/y.db"


def test_seed(conn):
    assert db.get_cash(conn) == 10000.0
    assert db.get_watchlist(conn) == db.DEFAULT_TICKERS


def test_init_idempotent_keeps_empty_watchlist(conn):
    for t in db.get_watchlist(conn):
        db.remove_from_watchlist(conn, t)
    db.init_db(conn)
    assert db.get_watchlist(conn) == []


def test_watchlist_add_remove_idempotent(conn):
    db.add_to_watchlist(conn, "PYPL")
    db.add_to_watchlist(conn, "PYPL")
    assert db.get_watchlist(conn).count("PYPL") == 1
    db.remove_from_watchlist(conn, "PYPL")
    db.remove_from_watchlist(conn, "PYPL")
    assert "PYPL" not in db.get_watchlist(conn)


def test_cash(conn):
    db.set_cash(conn, 123.45)
    assert db.get_cash(conn) == 123.45


def test_positions(conn):
    assert db.get_position(conn, "AAPL") is None
    db.upsert_position(conn, "AAPL", 10, 190.0)
    db.upsert_position(conn, "AAPL", 15, 191.0)
    assert db.get_position(conn, "AAPL")["quantity"] == 15
    assert [p["ticker"] for p in db.get_positions(conn)] == ["AAPL"]
    db.delete_position(conn, "AAPL")
    assert db.get_positions(conn) == []


def test_trade(conn):
    t = db.insert_trade(conn, "AAPL", "buy", 2.5, 100.0)
    assert t["quantity"] == 2.5 and t["executed_at"].endswith("Z")
    assert conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 1


def test_snapshots(conn):
    db.insert_snapshot(conn, 10000.0)
    db.insert_snapshot(conn, 10050.0)
    assert [s["total_value"] for s in db.get_snapshots(conn)] == [10000.0, 10050.0]


def test_chat_messages_last_n_oldest_first(conn):
    for i in range(5):
        db.insert_chat_message(conn, "user", f"m{i}")
    db.insert_chat_message(conn, "assistant", "ok", [{"type": "trade", "ticker": "AAPL"}])
    msgs = db.get_chat_messages(conn, limit=3)
    assert [m["content"] for m in msgs] == ["m3", "m4", "ok"]
    assert msgs[0]["actions"] is None
    assert msgs[-1]["actions"] == [{"type": "trade", "ticker": "AAPL"}]


def test_transaction_rollback(conn):
    with pytest.raises(ValueError):
        with db.transaction(conn):
            db.set_cash(conn, 1.0)
            raise ValueError
    assert db.get_cash(conn) == 10000.0


def test_transaction_commit(conn):
    with db.transaction(conn):
        db.set_cash(conn, 5.0)
    assert db.get_cash(conn) == 5.0
