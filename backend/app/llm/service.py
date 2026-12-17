"""One chat turn: build prompt, call LLM (or mock), execute actions, persist."""

import asyncio
import logging
import sqlite3

from app import db
from app.llm.actions import execute_actions
from app.llm.client import call_llm, is_mock, mock_response
from app.llm.prompt import build_messages
from app.llm.schema import ChatResponse
from app.portfolio import service as portfolio

logger = logging.getLogger(__name__)
HISTORY_LIMIT = 20
FALLBACK_MESSAGE = "Sorry, I couldn't process that - please try again."


async def get_reply(conn: sqlite3.Connection, user_message: str) -> ChatResponse | None:
    """Mock or real LLM reply; None when the call or parsing fails."""
    if is_mock():
        return mock_response(user_message)
    history = db.get_chat_messages(conn, limit=HISTORY_LIMIT)
    messages = build_messages(portfolio.get_portfolio(), portfolio.get_watchlist(),
                              history, user_message)
    try:
        return await asyncio.to_thread(call_llm, messages)
    except Exception:
        logger.exception("LLM call failed")
        return None


async def handle_chat(conn: sqlite3.Connection, user_message: str) -> dict:
    """Process a user message and return {message, actions}."""
    reply = await get_reply(conn, user_message)
    if reply is None:
        message, actions = FALLBACK_MESSAGE, []
    else:
        message, actions = reply.message, await execute_actions(reply)
    db.insert_chat_message(conn, "user", user_message)
    db.insert_chat_message(conn, "assistant", message, actions)
    return {"message": message, "actions": actions}
