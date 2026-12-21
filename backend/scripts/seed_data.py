"""Seed development data."""
import asyncio
import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.database import AsyncSessionLocal, engine
from app.models import Dish, Restaurant


DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_json(filename: str) -> list[dict]:
    with (DATA_DIR / filename).open(
        encoding="utf-8"
    ) as file:
        return json.load(file)


def validate_dataset(
    restaurants: list[dict],
    dishes: list[dict],
) -> None:
    restaurant_ids = {r["id"] for r in restaurants}
    dish_ids = {d["id"] for d in dishes}

    if len(restaurants) != 120 or len(restaurant_ids) != 120:
        raise ValueError("Expected 120 unique restaurants")

    if len(dishes) != 3000 or len(dish_ids) != 3000:
        raise ValueError("Expected 3000 unique dishes")

    if any(
        dish["restaurant_id"] not in restaurant_ids
        for dish in dishes
    ):
        raise ValueError("Dish references unknown restaurant")


async def seed() -> None:
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    validate_dataset(restaurants, dishes)

    for dish in dishes:
        dish["price_paise"] = dish.pop("price") * 100

    async with AsyncSessionLocal() as session:
        async with session.begin():

            # Insert or update restaurants.
            statement = insert(Restaurant).values(restaurants)

            statement = statement.on_conflict_do_update(
                index_elements=["id"],
                set_={
                    column.name: statement.excluded[column.name]
                    for column in Restaurant.__table__.columns
                    if column.name != "id"
                },
            )

            await session.execute(statement)

            # Insert or update dishes in batches.
            batch_size = 500

            for start in range(0, len(dishes), batch_size):
                batch = dishes[start:start + batch_size]

                statement = insert(Dish).values(batch)

                statement = statement.on_conflict_do_update(
                    index_elements=["id"],
                    set_={
                        column.name: statement.excluded[column.name]
                        for column in Dish.__table__.columns
                        if column.name != "id"
                    },
                )

                await session.execute(statement)

            restaurant_count = await session.scalar(
                select(func.count()).select_from(Restaurant)
            )

            dish_count = await session.scalar(
                select(func.count()).select_from(Dish)
            )

        print(f"Restaurants in database: {restaurant_count}")
        print(f"Dishes in database: {dish_count}")
        print("Dataset seeded successfully!")


async def main() -> None:
    try:
        await seed()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())