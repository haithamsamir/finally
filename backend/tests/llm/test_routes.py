"""GET/POST /api/chat via the router."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.llm.routes import router


def test_post_then_get(monkeypatch, calls):
    monkeypatch.setenv("LLM_MOCK", "true")
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    r = client.post("/api/chat", json={"message": "buy"})
    assert r.status_code == 200
    assert r.json()["message"] == "Buying 1 share of AAPL."
    assert r.json()["actions"][0]["status"] == "executed"
    history = client.get("/api/chat").json()
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[1]["actions"][0]["ticker"] == "AAPL"
