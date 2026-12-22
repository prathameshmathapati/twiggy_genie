"""Genie's chat stream and live order tracking, both as server-sent events."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator

import anthropic
from anyio import to_thread
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agent.llm import ModelError
from app.agent.store import open_chat
from app.api.deps import Token, UserId
from app.core import ratelimit
from app.core.config import get_settings
from app.core.errors import DomainError
from app.db.base import unit_of_work
from app.domain import orders

router = APIRouter(prefix="/api", tags=["genie"])
log = logging.getLogger("twiggy.genie")

MAX_HISTORY = 200
TRACK_EVERY_SECONDS = 2
TRACK_FOR_SECONDS = 900

_busy: set[int] = set()  # one turn at a time per user: turns share the cart and the history
_running: set[asyncio.Task] = set()


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: str | None = Field(None, max_length=40)
    confirm_id: str | None = Field(None, max_length=64, description="Set by the Confirm button")


def _event(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def _stream(events: AsyncIterator[str]) -> StreamingResponse:
    return StreamingResponse(
        events, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


def _causes(error: BaseException) -> list[BaseException]:
    """The MCP client runs in task groups, which wrap what is raised inside them."""
    if isinstance(error, BaseExceptionGroup):
        return [cause for inner in error.exceptions for cause in _causes(inner)]
    return [error]


def _explain(error: BaseException) -> str:
    for cause in _causes(error):
        if isinstance(cause, ModelError):
            return str(cause)
        if isinstance(cause, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)) or (
            isinstance(cause, TypeError) and "authentication" in str(cause)
        ):
            return "Genie has no working model credentials on this server."
        if isinstance(cause, (anthropic.RateLimitError, anthropic.InternalServerError)):
            return "The model is busy. Try again in a moment."
        if isinstance(cause, anthropic.APIError):
            return "The model request failed. Try again."
    return "Something went wrong. Check your orders before trying again."


def _open(user_id: int, conversation_id: str | None):
    with unit_of_work() as db:
        return open_chat(db, user_id, conversation_id)


@router.post("/chat")
async def chat(body: ChatIn, request: Request, user_id: UserId, token: Token) -> StreamingResponse:
    ratelimit.check(f"chat:{user_id}", get_settings().chat_rate_limit_per_minute)
    if user_id in _busy:
        raise DomainError("BUSY", "Genie is still answering your last message.", status=409)
    _busy.add(user_id)
    try:
        conversation = await to_thread.run_sync(_open, user_id, body.conversation_id)
        if len(conversation.messages) > MAX_HISTORY:
            raise DomainError("CHAT_TOO_LONG", "This chat is very long. Start a new one.", status=409)
    except BaseException:
        _busy.discard(user_id)
        raise

    queue: asyncio.Queue[dict | None] = asyncio.Queue()

    async def run() -> None:
        try:
            await request.app.state.genie.turn(
                conversation, user_id, token, body.message, body.confirm_id, queue.put
            )
        except Exception as error:
            log.exception("chat turn failed")
            await queue.put({"type": "error", "message": _explain(error)})
        finally:
            _busy.discard(user_id)
            await queue.put(None)

    # Its own task, so a closed browser tab cannot stop a turn halfway through an order.
    task = asyncio.create_task(run())
    _running.add(task)
    task.add_done_callback(_running.discard)

    async def events() -> AsyncIterator[str]:
        yield _event({"type": "conversation", "conversation_id": conversation.id})
        while (item := await queue.get()) is not None:
            yield _event(item)

    return _stream(events())


def _track(user_id: int, order_id: str):
    with unit_of_work() as db:
        return orders.track(db, user_id, order_id)


@router.get("/orders/{order_id}/events")
async def order_events(order_id: str, user_id: UserId) -> StreamingResponse:
    first = await to_thread.run_sync(_track, user_id, order_id)  # a 404 before the stream starts

    async def events() -> AsyncIterator[str]:
        view, last = first, None
        for _ in range(TRACK_FOR_SECONDS // TRACK_EVERY_SECONDS):
            if view.status != last:
                last = view.status
                yield _event(view.model_dump(mode="json"))
            if view.status in ("DELIVERED", "CANCELLED"):
                return
            await asyncio.sleep(TRACK_EVERY_SECONDS)
            view = await to_thread.run_sync(_track, user_id, order_id)

    return _stream(events())
