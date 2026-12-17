"""Prompt construction: system prompt, portfolio context, history."""

import json

SYSTEM_PROMPT = """You are FinAlly, an AI trading assistant in a simulated trading workstation.
- Analyze portfolio composition, risk concentration and P&L.
- Suggest trades with reasoning; execute trades when the user asks or agrees.
- Trades and watchlist changes run after you write your message, so describe them as intent
  ("Buying 10 shares of AAPL"), never as completed, and never state a fill price.
- Change the watchlist only when the user asks, or when recommending a ticker and saying so.
- Be concise and data-driven.
- Always respond with valid JSON: {"message": str, "trades": [{"ticker", "side": "buy"|"sell",
  "quantity"}], "watchlist_changes": [{"ticker", "action": "add"|"remove"}]}."""


def build_messages(
    portfolio: dict, watchlist: list[dict], history: list[dict], user_message: str
) -> list[dict]:
    """Assemble the LiteLLM message list for one chat turn."""
    context = {"portfolio": portfolio, "watchlist": watchlist}
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": "Current portfolio context:\n" + json.dumps(context)},
    ]
    messages += [{"role": m["role"], "content": m["content"]} for m in history]
    messages.append({"role": "user", "content": user_message})
    return messages
