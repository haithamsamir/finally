"""LLM call via LiteLLM -> OpenRouter (Cerebras), plus deterministic mock mode."""

import os

from app.llm.schema import ChatResponse, TradeRequest

MODEL = "openrouter/openai/gpt-oss-120b"
EXTRA_BODY = {"provider": {"order": ["cerebras"]}}


def is_mock() -> bool:
    """True when LLM_MOCK=true."""
    return os.getenv("LLM_MOCK", "").strip().lower() == "true"


def mock_response(user_message: str) -> ChatResponse:
    """Deterministic response used when LLM_MOCK=true (PLAN §9)."""
    if user_message.strip().lower().startswith("buy"):
        return ChatResponse(
            message="Buying 1 share of AAPL.",
            trades=[TradeRequest(ticker="AAPL", side="buy", quantity=1)],
        )
    return ChatResponse(message="This is a mock response from FinAlly.")


def call_llm(messages: list[dict]) -> ChatResponse:
    """Call the model with structured output and parse the reply."""
    from litellm import completion

    response = completion(
        model=MODEL,
        messages=messages,
        response_format=ChatResponse,
        reasoning_effort="low",
        extra_body=EXTRA_BODY,
    )
    return ChatResponse.model_validate_json(response.choices[0].message.content)
