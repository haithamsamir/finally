"""Structured output schema the LLM must return."""

from typing import Literal

from pydantic import BaseModel


class TradeRequest(BaseModel):
    """A trade the LLM wants to execute."""

    ticker: str
    side: Literal["buy", "sell"]
    quantity: float


class WatchlistChange(BaseModel):
    """A watchlist modification the LLM wants to make."""

    ticker: str
    action: Literal["add", "remove"]


class ChatResponse(BaseModel):
    """Complete structured LLM reply."""

    message: str
    trades: list[TradeRequest] = []
    watchlist_changes: list[WatchlistChange] = []
