"""FastAPI routes for GET/POST /api/chat."""

from fastapi import APIRouter
from pydantic import BaseModel

from app import db
from app.llm.service import handle_chat
from app.portfolio import service as portfolio

router = APIRouter()


class ChatRequest(BaseModel):
    """POST /api/chat body."""

    message: str


@router.get("/api/chat")
def chat_history() -> list[dict]:
    """Last 50 messages, oldest first."""
    with portfolio.connect() as conn:
        return db.get_chat_messages(conn, limit=50)


@router.post("/api/chat")
async def chat(req: ChatRequest) -> dict:
    """Send a message; always 200 with {message, actions}."""
    with portfolio.connect() as conn:
        return await handle_chat(conn, req.message)
