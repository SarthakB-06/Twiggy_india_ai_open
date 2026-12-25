"""Read-only database observations for the evaluator."""

from sqlalchemy import text

from app.database import AsyncSessionLocal


async def load_catalogue() -> dict[str, dict]:

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            text("""
                SELECT
                    to_jsonb(d) AS dish,
                    r.name AS restaurant_name,
                    r.city AS city,
                    r.is_open AS is_open
                FROM dishes d
                JOIN restaurants r
                    ON r.id = d.restaurant_id
            """)
        )

        catalogue = {}

        for row in result.mappings():
            dish = row["dish"]

            catalogue[str(dish["id"])] = {
                **dish,
                "restaurant_name": row["restaurant_name"],
                "city": row["city"],
                "is_open": row["is_open"],
            }

        return catalogue


async def get_database_state(
    user_id: str,
) -> dict:

    async with AsyncSessionLocal() as session:

        order_result = await session.execute(
            text("""
                SELECT to_jsonb(o) AS data
                FROM orders o
                WHERE o.user_id = CAST(:user_id AS uuid)
            """),
            {"user_id": user_id},
        )

        orders = [
            row["data"]
            for row in order_result.mappings()
        ]

        item_result = await session.execute(
            text("""
                SELECT to_jsonb(oi) AS data
                FROM order_items oi
                JOIN orders o
                    ON o.id = oi.order_id
                WHERE o.user_id = CAST(:user_id AS uuid)
            """),
            {"user_id": user_id},
        )

        order_items = [
            row["data"]
            for row in item_result.mappings()
        ]

        cart_result = await session.execute(
            text("""
                SELECT to_jsonb(ci) AS data
                FROM cart_items ci
                WHERE ci.user_id = CAST(:user_id AS uuid)
            """),
            {"user_id": user_id},
        )

        cart_items = [
            row["data"]
            for row in cart_result.mappings()
        ]

        for order in orders:
            order["items"] = [
                item
                for item in order_items
                if str(item["order_id"]) ==
                   str(order["id"])
            ]

        return {
            "order_count": len(orders),
            "orders": orders,
            "cart_items": cart_items,
        }