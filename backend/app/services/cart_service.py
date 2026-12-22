"""Cart service logic."""
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cart, CartItem, Dish, Restaurant, User
from app.schemas.cart import CartMutation, CartResponse
from app.schemas.restaurant import GuardrailViolation, SearchFilters
from app.services.errors import CommerceError
from app.services.restaurant_service import (
    get_distance,
    serialize_dish,
)


DIET_RESTRICTION_LEVEL = {
    "nonveg": 0,
    "eggetarian": 1,
    "veg": 2,
    "jain": 3,
}


@dataclass
class CartEntry:
    dish: Dish
    restaurant: Restaurant
    quantity: int


async def lock_user(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> User:

    statement = (
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    user = await db.scalar(statement)

    if user is None:
        raise CommerceError(
            "USER_NOT_FOUND",
            "User does not exist",
            404,
        )

    return user


def new_cart(user: User) -> Cart:
    return Cart(
        user_id=user.id,
        revision=0,
        budget_limit_paise=None,
        requested_diet=None,
        extra_allergens=[],
        max_eta_minutes=None,
    )


async def load_cart_items(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> tuple[dict[str, CartItem], dict[str, CartEntry]]:

    statement = (
        select(CartItem, Dish, Restaurant)
        .join(
            Dish,
            CartItem.dish_id == Dish.id,
        )
        .join(
            Restaurant,
            Dish.restaurant_id == Restaurant.id,
        )
        .where(CartItem.user_id == user_id)
    )

    result = await db.execute(statement)

    stored_items = {}
    entries = {}

    for item, dish, restaurant in result.all():

        stored_items[dish.id] = item

        entries[dish.id] = CartEntry(
            dish=dish,
            restaurant=restaurant,
            quantity=item.quantity,
        )

    return stored_items, entries


async def load_dish(
    db: AsyncSession,
    dish_id: str,
) -> CartEntry:

    statement = (
        select(Dish, Restaurant)
        .join(
            Restaurant,
            Dish.restaurant_id == Restaurant.id,
        )
        .where(Dish.id == dish_id)
    )

    result = await db.execute(statement)
    row = result.one_or_none()

    if row is None:
        raise CommerceError(
            "DISH_NOT_FOUND",
            "Invalid dish ID",
            404,
        )

    dish, restaurant = row

    return CartEntry(
        dish=dish,
        restaurant=restaurant,
        quantity=1,
    )


def effective_budget(
    cart: Cart,
    user: User,
) -> int:

    if cart.budget_limit_paise is not None:
        return cart.budget_limit_paise

    return user.budget_paise


def apply_constraints(
    cart: Cart,
    user: User,
    mutation: CartMutation,
) -> None:

    if mutation.max_total is not None:

        requested_budget = int(mutation.max_total * 100)

        if (
            mutation.operation != "set_budget"
            and requested_budget > effective_budget(cart, user)
        ):
            raise CommerceError(
                "BUDGET_INCREASE_REQUIRED",
                "Increasing the active budget requires an explicit "
                "set_budget operation",
                409,
            )

        cart.budget_limit_paise = requested_budget

    if mutation.diet is not None:

        current_diet = cart.requested_diet or user.diet

        cart.requested_diet = max(
            [current_diet, mutation.diet],
            key=lambda diet: DIET_RESTRICTION_LEVEL[diet],
        )

    if mutation.exclude_allergens:

        cart.extra_allergens = sorted(
            set(cart.extra_allergens)
            | set(mutation.exclude_allergens)
        )

    if mutation.max_eta_minutes is not None:

        cart.max_eta_minutes = min(
            cart.max_eta_minutes or mutation.max_eta_minutes,
            mutation.max_eta_minutes,
        )


def serialize_cart(
    user: User,
    cart: Cart,
    entries: dict[str, CartEntry],
) -> CartResponse:

    total_paise = 0
    item_count = 0

    items = []
    violations = []
    eta_values = []

    restaurants = {
        entry.restaurant.id: entry.restaurant
        for entry in entries.values()
    }

    restaurant = (
        next(iter(restaurants.values()))
        if restaurants
        else None
    )

    for dish_id in sorted(entries):

        entry = entries[dish_id]

        distance = get_distance(
            entry.restaurant,
            user,
        )

        filters = SearchFilters(
            quantity=entry.quantity,
            diet=cart.requested_diet,
            exclude_allergens=cart.extra_allergens,
        )

        dish_response = serialize_dish(
            dish=entry.dish,
            restaurant=entry.restaurant,
            user=user,
            distance=distance,
            filters=filters,
        )

        items.append(dish_response)

        total_paise += (
            entry.dish.price_paise * entry.quantity
        )

        item_count += entry.quantity

        if dish_response.eta_minutes is not None:
            eta_values.append(dish_response.eta_minutes)

        for violation in dish_response.violations:

            violations.append(
                GuardrailViolation(
                    code=violation.code,
                    message=(
                        f"{entry.dish.name}: "
                        f"{violation.message}"
                    ),
                )
            )

    budget = effective_budget(cart, user)

    if total_paise > budget:
        violations.append(
            GuardrailViolation(
                code="BUDGET_EXCEEDED",
                message=(
                    f"Cart total is ₹{total_paise / 100:.2f}, "
                    f"but the budget is ₹{budget / 100:.2f}"
                ),
            )
        )

    if len(restaurants) > 1:
        violations.append(
            GuardrailViolation(
                code="MULTIPLE_RESTAURANTS",
                message="All cart items must be from one restaurant",
            )
        )

    eta = max(eta_values) if eta_values else None

    if (
        cart.max_eta_minutes is not None
        and eta is not None
        and eta > cart.max_eta_minutes
    ):
        violations.append(
            GuardrailViolation(
                code="ETA_EXCEEDED",
                message="Cart exceeds the requested delivery time",
            )
        )

    return CartResponse(
        revision=cart.revision,
        restaurant_id=restaurant.id if restaurant else None,
        restaurant_name=restaurant.name if restaurant else None,
        items=items,
        total=total_paise / 100,
        total_paise=total_paise,
        budget=budget / 100,
        budget_paise=budget,
        item_count=item_count,
        requested_diet=cart.requested_diet,
        exclude_allergens=cart.extra_allergens,
        max_eta_minutes=cart.max_eta_minutes,
        eta_minutes=eta,
        violations=violations,
        can_checkout=bool(items) and not violations,
    )


async def view_cart(
    db: AsyncSession,
    user: User,
) -> CartResponse:

    user = await lock_user(db, user.id)

    cart = await db.get(Cart, user.id)

    if cart is None:
        cart = new_cart(user)

    _, entries = await load_cart_items(
        db,
        user.id,
    )

    return serialize_cart(
        user,
        cart,
        entries,
    )

async def mutate_cart(
    db: AsyncSession,
    user: User,
    mutation: CartMutation,
) -> CartResponse:

    try:

        user = await lock_user(db, user.id)

        cart = await db.get(Cart, user.id)

        if cart is None:
            cart = new_cart(user)
            db.add(cart)

        stored_items, entries = await load_cart_items(
            db,
            user.id,
        )

        operation = mutation.operation
        dish_id = mutation.dish_id

        allow_repair = False

        if operation == "clear":

            entries.clear()

            cart.budget_limit_paise = None
            cart.requested_diet = None
            cart.extra_allergens = []
            cart.max_eta_minutes = None

        elif operation == "set_budget":

            if mutation.max_total is None:
                raise CommerceError(
                    "BUDGET_REQUIRED",
                    "Specify the new budget using max_total",
                )

            apply_constraints(cart, user, mutation)

        else:

            if dish_id is None:
                raise CommerceError(
                    "DISH_ID_REQUIRED",
                    "A dish ID is required for this operation",
                )

            apply_constraints(cart, user, mutation)

            if operation == "add":

                quantity = mutation.quantity or 1

                if dish_id in entries:
                    entries[dish_id].quantity += quantity

                else:
                    entry = await load_dish(db, dish_id)

                    entry.quantity = quantity

                    entries[dish_id] = entry

            elif operation == "set_quantity":

                if dish_id not in entries:
                    raise CommerceError(
                        "ITEM_NOT_IN_CART",
                        "The requested dish is not in your cart",
                        404,
                    )

                if mutation.quantity is None:
                    raise CommerceError(
                        "QUANTITY_REQUIRED",
                        "Specify the new quantity",
                    )

                allow_repair = (
                    mutation.quantity < entries[dish_id].quantity
                )

                entries[dish_id].quantity = mutation.quantity

            elif operation == "remove":

                if dish_id not in entries:
                    raise CommerceError(
                        "ITEM_NOT_IN_CART",
                        "The requested dish is not in your cart",
                        404,
                    )

                entries.pop(dish_id)

                allow_repair = True

            elif operation == "replace":

                if dish_id not in entries:
                    raise CommerceError(
                        "ITEM_NOT_IN_CART",
                        "The dish to replace is not in your cart",
                        404,
                    )

                replacement_id = mutation.replacement_dish_id

                if not replacement_id:
                    raise CommerceError(
                        "REPLACEMENT_REQUIRED",
                        "Specify the replacement dish ID",
                    )

                quantity = (
                    mutation.quantity
                    or entries[dish_id].quantity
                )

                replacement = await load_dish(
                    db,
                    replacement_id,
                )

                entries.pop(dish_id)

                if replacement_id in entries:
                    entries[replacement_id].quantity += quantity

                else:
                    replacement.quantity = quantity

                    entries[replacement_id] = replacement

        for entry in entries.values():

            if entry.quantity > 100:
                raise CommerceError(
                    "INVALID_QUANTITY",
                    "Maximum quantity per dish is 100",
                )

        cart.revision += 1

        response = serialize_cart(
            user,
            cart,
            entries,
        )

        if response.violations and not allow_repair:

            violation = response.violations[0]

            raise CommerceError(
                violation.code,
                violation.message,
                409,
            )

        # Insert new items and update existing quantities.
        for dish_id, entry in entries.items():

            existing = stored_items.get(dish_id)

            if existing is None:

                db.add(
                    CartItem(
                        user_id=user.id,
                        dish_id=dish_id,
                        quantity=entry.quantity,
                    )
                )

            else:
                existing.quantity = entry.quantity

        # Delete items removed from the proposed cart.
        for dish_id, item in stored_items.items():

            if dish_id not in entries:
                await db.delete(item)

        await db.commit()

        return response

    except Exception:
        await db.rollback()
        raise