"""Restaurant API routes."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.api.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from app.schemas.restaurant import (
    MenuResponse,
    SearchFilters,
    SearchResponse,
)
from app.services import restaurant_service


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"],
)


@router.get(
    "/search",
    response_model=SearchResponse,
)
async def search(
    filters: Annotated[SearchFilters, Query()],
    user: CurrentUser,
    db: DatabaseSession,
):
    return await restaurant_service.search_restaurants(
        db=db,
        user=user,
        filters=filters,
    )


@router.get(
    "/{restaurant_id}/menu",
    response_model=MenuResponse,
)
async def get_menu(
    restaurant_id: str,
    user: CurrentUser,
    db: DatabaseSession,
    eligible_only: bool = False,
):
    menu = await restaurant_service.get_menu(
        db=db,
        user=user,
        restaurant_id=restaurant_id,
        eligible_only=eligible_only,
    )

    if menu is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    return menu