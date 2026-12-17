"""Execute LLM-requested actions: watchlist changes first, then trades."""

from app.llm.schema import ChatResponse
from app.portfolio import service as portfolio


async def run_watchlist_change(ticker: str, action: str) -> dict:
    """Apply one watchlist change and report its status."""
    result = {"type": "watchlist", "ticker": ticker, "action": action}
    try:
        if action == "add":
            result["ticker"] = await portfolio.add_to_watchlist(ticker)
        else:
            result["ticker"] = await portfolio.remove_from_watchlist(ticker)
    except portfolio.TradeError as e:
        return {**result, "status": "failed", "error": str(e)}
    return {**result, "status": "executed", "error": None}


async def run_trade(ticker: str, side: str, quantity: float) -> dict:
    """Execute one trade and report its status and fill price."""
    result = {"type": "trade", "ticker": ticker, "side": side, "quantity": quantity}
    try:
        trade = await portfolio.execute_trade(ticker, quantity, side)
    except portfolio.TradeError as e:
        return {**result, "status": "failed", "price": None, "error": str(e)}
    return {**result, "ticker": trade["ticker"], "quantity": trade["quantity"],
            "status": "executed", "price": trade["price"], "error": None}


async def execute_actions(response: ChatResponse) -> list[dict]:
    """Run all watchlist changes, then all trades, sequentially."""
    actions = [await run_watchlist_change(c.ticker, c.action) for c in response.watchlist_changes]
    actions += [await run_trade(t.ticker, t.side, t.quantity) for t in response.trades]
    return actions
