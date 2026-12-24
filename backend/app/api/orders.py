"""Order API routes."""
import uuid

from fastapi import APIRouter, HTTPException

from app.api.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from app.schemas.order import (
    OrderResponse,
    PlacementResponse,
    PlaceOrderRequest,
    PreviewResponse,
)
from app.services import order_service
from app.services.errors import CommerceError
import asyncio
import json
import logging

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse

from app.database import AsyncSessionLocal
router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"],
)


def to_http_error(error: CommerceError) -> HTTPException:

    return HTTPException(
        status_code=error.status_code,
        detail={
            "code": error.code,
            "message": error.message,
        },
    )


@router.post(
    "/preview",
    response_model=PreviewResponse,
)
async def preview_order(
    user: CurrentUser,
    db: DatabaseSession,
):
    try:

        return await order_service.preview_order(
            db,
            user,
        )

    except CommerceError as error:
        raise to_http_error(error) from error


@router.post(
    "/place",
    response_model=PlacementResponse,
)
async def place_order(
    body: PlaceOrderRequest,
    user: CurrentUser,
    db: DatabaseSession,
):
    try:

        return await order_service.place_order(
            db,
            user,
            body.confirmation_id,
        )

    except CommerceError as error:
        raise to_http_error(error) from error


@router.get(
    "/{order_id}",
    response_model=OrderResponse,
)
async def track_order(
    order_id: uuid.UUID,
    user: CurrentUser,
    db: DatabaseSession,
):
    try:

        return await order_service.track_order(
            db,
            user,
            order_id,
        )

    except CommerceError as error:
        raise to_http_error(error) from error


@router.post(
    "/{order_id}/cancel",
    response_model=OrderResponse,
)
async def cancel_order(
    order_id: uuid.UUID,
    user: CurrentUser,
    db: DatabaseSession,
):
    try:

        return await order_service.cancel_order(
            db,
            user,
            order_id,
        )

    except CommerceError as error:
        raise to_http_error(error) from error


logger = logging.getLogger(__name__)


def sse_event(event: str, data: dict) -> str:
    payload = json.dumps(
        data,
        ensure_ascii=False,
    )

    return f"event: {event}\ndata: {payload}\n\n"


@router.get("/{order_id}/events")
async def stream_order_status(
    order_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
):
    async def read_snapshot():
        async with AsyncSessionLocal() as session:
            order = await order_service.track_order(
                session,
                user,
                order_id,
            )

            return jsonable_encoder(order)

    # Verify ownership and existence before opening
    # the stream. Unauthorized orders must be rejected.
    initial_snapshot = await read_snapshot()

    async def generate():
        previous = initial_snapshot

        yield sse_event(
            "order_status",
            initial_snapshot,
        )

        try:
            # Bound the lifetime of each connection.
            for _ in range(90):
                if await request.is_disconnected():
                    return

                if previous.get("status") in {
                    "DELIVERED",
                    "CANCELLED",
                }:
                    yield sse_event(
                        "done",
                        {"reason": "terminal_status"},
                    )
                    return

                await asyncio.sleep(1)

                current = await read_snapshot()

                if current != previous:
                    yield sse_event(
                        "order_status",
                        current,
                    )

                    previous = current

                elif previous.get("status") not in {
                    "DELIVERED",
                    "CANCELLED",
                }:
                    yield ": keep-alive\n\n"

            yield sse_event(
                "done",
                {"reason": "connection_timeout"},
            )

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception(
                "Order status stream failed"
            )

            yield sse_event(
                "error",
                {
                    "message": (
                        "Unable to update order status."
                    )
                },
            )

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )
