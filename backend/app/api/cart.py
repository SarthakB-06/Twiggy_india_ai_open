"""Cart API routes."""
from fastapi import APIRouter, HTTPException

from app.api.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from app.schemas.cart import CartMutation, CartResponse
from app.services import cart_service
from app.services.errors import CommerceError


router = APIRouter(
    prefix="/api/cart",
    tags=["Cart"],
)


@router.get(
    "",
    response_model=CartResponse,
)
async def view_cart(
    user: CurrentUser,
    db: DatabaseSession,
):
    return await cart_service.view_cart(
        db,
        user,
    )


@router.post(
    "/items",
    response_model=CartResponse,
)
async def mutate_cart(
    body: CartMutation,
    user: CurrentUser,
    db: DatabaseSession,
):
    try:
        return await cart_service.mutate_cart(
            db,
            user,
            body,
        )

    except CommerceError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={
                "code": error.code,
                "message": error.message,
            },
        ) from error