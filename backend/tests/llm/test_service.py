"""Chat turn: action ordering, failures, fallback, persistence."""

from app import db
from app.llm import service
from app.llm.schema import ChatResponse


def fake_llm(monkeypatch, reply):
    monkeypatch.setenv("LLM_MOCK", "false")
    def call(messages):
        if isinstance(reply, Exception):
            raise reply
        return ChatResponse.model_validate_json(reply)
    monkeypatch.setattr(service, "call_llm", call)


async def test_watchlist_before_trades(monkeypatch, conn, calls):
    fake_llm(monkeypatch, '{"message": "Adding and buying PYPL.",'
             ' "trades": [{"ticker": "PYPL", "side": "buy", "quantity": 1}],'
             ' "watchlist_changes": [{"ticker": "PYPL", "action": "add"}]}')
    out = await service.handle_chat(conn, "add and buy pypl")
    assert [c[0] for c in calls] == ["add", "trade"]
    assert out["actions"][0] == {"type": "watchlist", "ticker": "PYPL", "action": "add",
                                 "status": "executed", "error": None}
    assert out["actions"][1]["status"] == "executed" and out["actions"][1]["price"] == 190.5


async def test_failed_actions_reported(monkeypatch, conn, calls):
    fake_llm(monkeypatch, '{"message": "Trying.",'
             ' "trades": [{"ticker": "FAIL", "side": "buy", "quantity": 1}],'
             ' "watchlist_changes": [{"ticker": "BRK.B", "action": "add"}]}')
    out = await service.handle_chat(conn, "x")
    assert out["actions"][0]["status"] == "failed" and out["actions"][0]["error"] == "Invalid ticker"
    assert out["actions"][1] == {"type": "trade", "ticker": "FAIL", "side": "buy", "quantity": 1,
                                 "status": "failed", "price": None, "error": "Insufficient cash"}


async def test_llm_failure_fallback(monkeypatch, conn, calls):
    fake_llm(monkeypatch, RuntimeError("boom"))
    out = await service.handle_chat(conn, "buy aapl")
    assert out == {"message": service.FALLBACK_MESSAGE, "actions": []}
    assert calls == []


async def test_malformed_json_fallback(monkeypatch, conn, calls):
    fake_llm(monkeypatch, "not json")
    out = await service.handle_chat(conn, "hi")
    assert out["message"] == service.FALLBACK_MESSAGE


async def test_mock_mode_persists(monkeypatch, conn, calls):
    monkeypatch.setenv("LLM_MOCK", "true")
    out = await service.handle_chat(conn, "buy")
    assert calls == [("trade", "AAPL", "buy", 1)]
    msgs = db.get_chat_messages(conn)
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert msgs[0]["actions"] is None and msgs[1]["actions"] == out["actions"]


async def test_history_sent_to_llm(monkeypatch, conn, calls):
    db.insert_chat_message(conn, "user", "earlier")
    seen = {}
    monkeypatch.setenv("LLM_MOCK", "false")
    def call(messages):
        seen["messages"] = messages
        return ChatResponse(message="ok")
    monkeypatch.setattr(service, "call_llm", call)
    await service.handle_chat(conn, "now")
    contents = [m["content"] for m in seen["messages"]]
    assert contents[-2:] == ["earlier", "now"] and "AAPL" in contents[1]
