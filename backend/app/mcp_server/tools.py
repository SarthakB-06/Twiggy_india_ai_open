"""MCP tool definitions."""
from decimal import Decimal
from typing import Literal

from mcp.server.fastmcp import Context, FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations

from app.database import AsyncSessionLocal
from app.mcp_server.auth import get_current_mcp_user
from app.schemas.profile import Diet

from app.schemas.restaurant import (
    MenuResponse,
    SearchFilters,
    SearchResponse,
)

from app.services import restaurant_service


def register_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="search_restaurants",
        annotations=ToolAnnotations(readOnlyHint=True),
    )
    async def search_restaurants(
        ctx: Context,
        query: str | None = None,
        restaurant_name: str | None = None,
        dish_name: str | None = None,
        cuisine: str | None = None,
        diet: Diet | None = None,
        exclude_allergens: list[str] | None = None,
        max_price: Decimal | None = None,
        max_total: Decimal | None = None,
        quantity: int = 1,
        min_rating: float | None = None,
        min_spice_level: int | None = None,
        max_spice_level: int | None = None,
        max_eta_minutes: int | None = None,
        sort_by: Literal["rating", "price", "eta"] = "rating",
        limit: int = 5,
        dishes_per_restaurant: int = 3,
    ) -> SearchResponse:
        """
        Search open restaurants and eligible dishes in the
        authenticated user's delivery city.

        Automatically respects the user's saved diet and allergens.
        Additional dietary and allergen restrictions may be supplied.

        max_price is the maximum price per dish in INR.
        max_total is the maximum total price for the requested
        quantity in INR.

        Spice levels range from 0 to 5.
        Delivery ETA is measured in minutes.

        Returns matching restaurants and dish IDs that can be
        used in subsequent cart operations.
        """

        filters = SearchFilters(
            query=query,
            restaurant_name=restaurant_name,
            dish_name=dish_name,
            cuisine=cuisine,
            diet=diet,
            exclude_allergens=exclude_allergens or [],
            max_price=max_price,
            max_total=max_total,
            quantity=quantity,
            min_rating=min_rating,
            min_spice_level=min_spice_level,
            max_spice_level=max_spice_level,
            max_eta_minutes=max_eta_minutes,
            sort_by=sort_by,
            limit=limit,
            dishes_per_restaurant=dishes_per_restaurant,
        )

        async with AsyncSessionLocal() as db:

            user = await get_current_mcp_user(ctx, db)

            return await restaurant_service.search_restaurants(
                db=db,
                user=user,
                filters=filters,
            )

    @mcp.tool(
        name="get_menu",
        annotations=ToolAnnotations(readOnlyHint=True),
    )
    async def get_menu(
        ctx: Context,
        restaurant_id: str,
        eligible_only: bool = False,
    ) -> MenuResponse:
        """
        Retrieve a restaurant's menu using its exact restaurant ID.

        Returns dish IDs, prices, diet compatibility, allergens,
        spice levels, preparation times and estimated delivery times.

        Each dish indicates whether it is eligible for the current
        user and includes reasons for any policy violations.

        Set eligible_only to true to return only eligible dishes.
        """

        async with AsyncSessionLocal() as db:

            user = await get_current_mcp_user(ctx, db)

            menu = await restaurant_service.get_menu(
                db=db,
                user=user,
                restaurant_id=restaurant_id,
                eligible_only=eligible_only,
            )

            if menu is None:
                raise ToolError(
                    "RESTAURANT_NOT_FOUND: Invalid restaurant ID"
                )

            return menu