"""Portfolio, watchlist and health REST endpoints."""

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.portfolio import service

router = APIRouter(prefix="/api")


class TradeRequest(BaseModel):
    """Body of POST /api/portfolio/trade."""

    ticker: str
    quantity: float
    side: Literal["buy", "sell"]


class WatchlistRequest(BaseModel):
    """Body of POST /api/watchlist."""

    ticker: str


@router.get("/health")
async def health() -> dict:
    """Liveness check."""
    return {"status": "ok"}


@router.get("/portfolio")
async def portfolio() -> dict:
    """Current positions, cash and totals."""
    return service.get_portfolio()


@router.get("/portfolio/history")
async def history() -> list[dict]:
    """Portfolio value snapshots over time."""
    return service.get_history()


@router.post("/portfolio/trade")
async def trade(req: TradeRequest) -> dict:
    """Execute a market order."""
    try:
        return await service.execute_trade(req.ticker, req.quantity, req.side)
    except service.TradeError as e:
        raise HTTPException(400, str(e))


@router.get("/watchlist")
async def watchlist() -> list[dict]:
    """Watchlist tickers with latest prices."""
    return service.get_watchlist()


@router.post("/watchlist")
async def add_watchlist(req: WatchlistRequest) -> dict:
    """Add a ticker to the watchlist (idempotent)."""
    try:
        return {"ticker": await service.add_to_watchlist(req.ticker)}
    except service.TradeError as e:
        raise HTTPException(400, str(e))


@router.delete("/watchlist/{ticker}")
async def remove_watchlist(ticker: str) -> dict:
    """Remove a ticker from the watchlist (idempotent)."""
    try:
        return {"ticker": await service.remove_from_watchlist(ticker)}
    except service.TradeError as e:
        raise HTTPException(400, str(e))
