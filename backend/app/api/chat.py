"""Chat API routes."""
import asyncio
import json
import logging

from contextlib import suppress
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials

from app.api.dependencies import (
    CurrentUser,
    DatabaseSession,
    bearer_scheme,
)
from app.agent.chat_service import run_turn
from app.models import Conversation
from app.schemas.chat import (
    ChatRequest,
    ChatHistoryResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/chat",
    tags=["Genie"],
)

@router.post("")
async def chat(
    body: ChatRequest,
    user: CurrentUser,
    credentials: Annotated[
        HTTPAuthorizationCredentials,
        Depends(bearer_scheme),
    ],
):

    user_id = user.id

    token = credentials.credentials

    profile = {
        "diet": user.diet,
        "allergens": list(user.allergens),
        "city": user.city,
        "budget": user.budget_paise / 100,
    }

    queue = asyncio.Queue()

    def emit(event: str, data: dict) -> None:

        queue.put_nowait((event, data))

    async def worker():

        try:

            await run_turn(
                user_id=user_id,
                token=token,
                profile=profile,
                user_message=body.message,
                emit=emit,
            )

        except Exception:

            logger.exception("Genie turn failed")

            emit(
                "error",
                {
                    "message": (
                        "Genie encountered an error. "
                        "Please try again."
                    )
                },
            )

        finally:

            queue.put_nowait(None)

    async def event_stream():

        task = asyncio.create_task(worker())

        try:

            while True:

                item = await queue.get()

                if item is None:
                    break

                event, data = item

                payload = json.dumps(
                    data,
                    ensure_ascii=False,
                )

                yield (
                    f"event: {event}\n"
                    f"data: {payload}\n\n"
                )

        finally:

            if not task.done():
                task.cancel()

            with suppress(asyncio.CancelledError):
                await task

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

@router.get(
    "/history",
    response_model=ChatHistoryResponse,
)
async def get_history(
    user: CurrentUser,
    db: DatabaseSession,
):

    conversation = await db.get(
        Conversation,
        user.id,
    )

    if conversation is None:
        return ChatHistoryResponse(messages=[])

    pending = conversation.pending

    public_pending = None

    if pending:

        public_pending = {
            key: value
            for key, value in pending.items()
            if key != "confirmation_id"
        }

    return ChatHistoryResponse(
        messages=conversation.history,
        pending=public_pending,
        last_order_id=conversation.last_order_id,
    )