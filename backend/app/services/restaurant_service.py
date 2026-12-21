"""Restaurant service logic."""
from collections import defaultdict

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Dish, Restaurant, User
from app.schemas.restaurant import (
    DishResponse,
    MenuResponse,
    RestaurantMatch,
    RestaurantResponse,
    SearchFilters,
    SearchResponse,
)
from app.services.eta import calculate_eta, haversine_distance
from app.services.guardrails import validate_dish


def get_distance(
    restaurant: Restaurant,
    user: User,
) -> float | None:

    if restaurant.city != user.city:
        return None

    return haversine_distance(
        user.latitude,
        user.longitude,
        restaurant.lat,
        restaurant.lng,
    )


def serialize_restaurant(
    restaurant: Restaurant,
    distance: float | None,
) -> RestaurantResponse:

    return RestaurantResponse(
        id=restaurant.id,
        name=restaurant.name,
        city=restaurant.city,
        cuisine=restaurant.cuisine,
        rating=restaurant.rating,
        price_band=restaurant.price_band,
        is_open=restaurant.is_open,
        open_hours=restaurant.open_hours,
        distance_km=round(distance, 2)
        if distance is not None
        else None,
    )


def serialize_dish(
    dish: Dish,
    restaurant: Restaurant,
    user: User,
    distance: float | None,
    filters: SearchFilters | None = None,
) -> DishResponse:

    violations = validate_dish(
        user=user,
        restaurant=restaurant,
        dish=dish,
        requested_diet=filters.diet if filters else None,
        extra_allergens=filters.exclude_allergens if filters else None,
    )

    quantity = filters.quantity if filters else 1

    eta = (
        calculate_eta(dish.prep_minutes, distance)
        if distance is not None
        else None
    )

    return DishResponse(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=dish.allergens,
        price=dish.price_paise / 100,
        quantity=quantity,
        line_total=dish.price_paise * quantity / 100,
        rating=dish.rating,
        prep_minutes=dish.prep_minutes,
        eta_minutes=eta,
        eligible=not violations,
        violations=violations,
    )


def dish_sort_key(dish: DishResponse, sort_by: str):
    eta = (
        dish.eta_minutes
        if dish.eta_minutes is not None
        else float("inf")
    )

    if sort_by == "price":
        return dish.price, eta, -dish.rating, dish.id

    if sort_by == "eta":
        return eta, dish.price, -dish.rating, dish.id

    return -dish.rating, eta, dish.price, dish.id


def restaurant_sort_key(
    restaurant: RestaurantMatch,
    sort_by: str,
):
    best_dish = restaurant.matching_dishes[0]

    if sort_by == "rating":
        return (
            -restaurant.rating,
            *dish_sort_key(best_dish, sort_by),
            restaurant.id,
        )

    return (
        *dish_sort_key(best_dish, sort_by),
        -restaurant.rating,
        restaurant.id,
    )


async def search_restaurants(
    db: AsyncSession,
    user: User,
    filters: SearchFilters,
) -> SearchResponse:

    max_total_paise = (
        int(filters.max_total * 100)
        if filters.max_total is not None
        else user.budget_paise
    )

    max_item_price = max_total_paise // filters.quantity

    if filters.max_price is not None:
        max_item_price = min(
            max_item_price,
            int(filters.max_price * 100),
        )

    statement = (
        select(Restaurant, Dish)
        .join(
            Dish,
            Dish.restaurant_id == Restaurant.id,
        )
        .where(
            Restaurant.city == user.city,
            Restaurant.is_open.is_(True),
            Dish.price_paise <= max_item_price,
        )
    )

    if filters.cuisine:
        statement = statement.where(
            func.lower(Restaurant.cuisine).contains(
                filters.cuisine.strip().lower(),
                autoescape=True,
            )
        )

    if filters.restaurant_name:
        statement = statement.where(
            func.lower(Restaurant.name).contains(
                filters.restaurant_name.strip().lower(),
                autoescape=True,
            )
        )

    if filters.dish_name:
        statement = statement.where(
            func.lower(Dish.name).contains(
                filters.dish_name.strip().lower(),
                autoescape=True,
            )
        )

    if filters.query:
        query = filters.query.strip().lower()

        statement = statement.where(
            or_(
                func.lower(Restaurant.name).contains(
                    query,
                    autoescape=True,
                ),
                func.lower(Dish.name).contains(
                    query,
                    autoescape=True,
                ),
                func.lower(Restaurant.cuisine).contains(
                    query,
                    autoescape=True,
                ),
            )
        )

    if filters.min_rating is not None:
        statement = statement.where(
            Restaurant.rating >= filters.min_rating
        )

    if filters.min_spice_level is not None:
        statement = statement.where(
            Dish.spice_level >= filters.min_spice_level
        )

    if filters.max_spice_level is not None:
        statement = statement.where(
            Dish.spice_level <= filters.max_spice_level
        )

    result = await db.execute(statement)

    grouped_dishes: dict[str, list[DishResponse]] = defaultdict(list)

    restaurants: dict[str, RestaurantResponse] = {}

    for restaurant, dish in result.all():

        if restaurant.id not in restaurants:
            distance = get_distance(restaurant, user)

            restaurants[restaurant.id] = serialize_restaurant(
                restaurant,
                distance,
            )

        distance = get_distance(restaurant, user)

        dish_response = serialize_dish(
            dish=dish,
            restaurant=restaurant,
            user=user,
            distance=distance,
            filters=filters,
        )

        if not dish_response.eligible:
            continue

        if (
            filters.max_eta_minutes is not None
            and (
                dish_response.eta_minutes is None
                or dish_response.eta_minutes > filters.max_eta_minutes
            )
        ):
            continue

        grouped_dishes[restaurant.id].append(dish_response)

    matches: list[RestaurantMatch] = []

    for restaurant_id, dishes in grouped_dishes.items():

        ranked_dishes = sorted(
            dishes,
            key=lambda dish: dish_sort_key(
                dish,
                filters.sort_by,
            ),
        )

        matches.append(
            RestaurantMatch(
                **restaurants[restaurant_id].model_dump(),
                matching_dishes=ranked_dishes[
                    :filters.dishes_per_restaurant
                ],
                match_count=len(ranked_dishes),
            )
        )

    matches.sort(
        key=lambda restaurant: restaurant_sort_key(
            restaurant,
            filters.sort_by,
        )
    )

    return SearchResponse(
        restaurants=matches[:filters.limit],
        total_restaurants=len(matches),
        total_dishes=sum(
            len(dishes) for dishes in grouped_dishes.values()
        ),
        applied_max_total=max_total_paise / 100,
    )


async def get_menu(
    db: AsyncSession,
    user: User,
    restaurant_id: str,
    eligible_only: bool = False,
) -> MenuResponse | None:

    restaurant = await db.get(Restaurant, restaurant_id)

    if restaurant is None:
        return None

    statement = (
        select(Dish)
        .where(Dish.restaurant_id == restaurant_id)
        .order_by(Dish.id)
    )

    result = await db.scalars(statement)

    distance = get_distance(restaurant, user)

    dishes = [
        serialize_dish(
            dish=dish,
            restaurant=restaurant,
            user=user,
            distance=distance,
        )
        for dish in result.all()
    ]

    if eligible_only:
        dishes = [
            dish for dish in dishes if dish.eligible
        ]

    return MenuResponse(
        restaurant=serialize_restaurant(
            restaurant,
            distance,
        ),
        dishes=dishes,
    )