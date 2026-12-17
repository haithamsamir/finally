"""Schema parsing and mock mode."""

import pytest
from pydantic import ValidationError

from app.llm.client import is_mock, mock_response
from app.llm.schema import ChatResponse


def test_parse_message_only():
    r = ChatResponse.model_validate_json('{"message": "hi"}')
    assert r.trades == [] and r.watchlist_changes == []


def test_parse_full():
    r = ChatResponse.model_validate_json(
        '{"message": "ok", "trades": [{"ticker": "AAPL", "side": "buy", "quantity": 2.5}],'
        ' "watchlist_changes": [{"ticker": "PYPL", "action": "add"}]}')
    assert r.trades[0].quantity == 2.5 and r.watchlist_changes[0].action == "add"


@pytest.mark.parametrize("bad", ["not json", '{"trades": []}',
                                 '{"message": "x", "trades": [{"ticker": "A", "side": "hold", "quantity": 1}]}'])
def test_malformed_raises(bad):
    with pytest.raises(ValidationError):
        ChatResponse.model_validate_json(bad)


def test_mock_buy():
    r = mock_response("BUY something")
    assert r.message == "Buying 1 share of AAPL."
    assert [(t.ticker, t.side, t.quantity) for t in r.trades] == [("AAPL", "buy", 1)]


def test_mock_other():
    r = mock_response("hello")
    assert r.message == "This is a mock response from FinAlly." and r.trades == []


def test_is_mock(monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "true")
    assert is_mock()
    monkeypatch.setenv("LLM_MOCK", "false")
    assert not is_mock()
