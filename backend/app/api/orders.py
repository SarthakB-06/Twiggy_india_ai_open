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