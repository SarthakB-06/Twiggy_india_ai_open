"""Order service logic."""
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import (
    Cart,
    CartItem,
    Order,
    OrderConfirmation,
    OrderItem,
    User,
)
from app.schemas.cart import CartResponse
from app.schemas.order import (
    OrderEvent,
    OrderItemResponse,
    OrderResponse,
    PlacementResponse,
    PreviewResponse,
)
from app.services import cart_service
from app.services.errors import CommerceError
from app.services.simulator import (
    advance_order,
    create_order_schedule,
    get_scheduled_events,
)


LARGE_ORDER_THRESHOLD_PAISE = 200_000


def cart_fingerprint(cart: CartResponse) -> str:

    payload = json.dumps(
        cart.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


async def checked_cart(
    db: AsyncSession,
    user: User,
):
    cart = await db.get(Cart, user.id)

    if cart is None:
        raise CommerceError(
            "EMPTY_CART",
            "Your cart is empty",
            409,
        )

    _, entries = await cart_service.load_cart_items(
        db,
        user.id,
    )

    response = cart_service.serialize_cart(
        user,
        cart,
        entries,
    )

    if not response.items:
        raise CommerceError(
            "EMPTY_CART",
            "Your cart is empty",
            409,
        )

    if response.violations:

        violation = response.violations[0]

        raise CommerceError(
            violation.code,
            violation.message,
            409,
        )

    return cart, entries, response


async def serialize_order(
    db: AsyncSession,
    order: Order,
) -> OrderResponse:

    result = await db.scalars(
        select(OrderItem)
        .where(OrderItem.order_id == order.id)
        .order_by(OrderItem.dish_id)
    )

    items = [
        OrderItemResponse(
            dish_id=item.dish_id,
            dish_name=item.dish_name,
            quantity=item.quantity,
            price=item.price_paise / 100,
            line_total=(
                item.price_paise * item.quantity / 100
            ),
            veg_type=item.veg_type,
            jain_friendly=item.jain_friendly,
            allergens=item.allergens,
        )
        for item in result.all()
    ]

    cutoff = (
        order.cancelled_at
        or datetime.now(timezone.utc)
    )

    timeline = [
        OrderEvent(
            status=status,
            timestamp=timestamp,
        )
        for status, timestamp in get_scheduled_events(order)
        if timestamp <= cutoff
    ]

    if order.cancelled_at is not None:

        timeline.append(
            OrderEvent(
                status="CANCELLED",
                timestamp=order.cancelled_at,
            )
        )

    return OrderResponse(
        order_id=order.id,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant_name,
        status=order.status,
        items=items,
        total=order.total_paise / 100,
        total_paise=order.total_paise,
        city=order.city,
        address=order.address,
        eta_minutes=order.eta_minutes,
        placed_at=order.placed_at,
        estimated_delivery_at=order.delivered_at,
        timeline=timeline,
    )


async def preview_order(
    db: AsyncSession,
    user: User,
) -> PreviewResponse:

    try:

        user = await cart_service.lock_user(
            db,
            user.id,
        )

        _, _, response = await checked_cart(
            db,
            user,
        )

        now = datetime.now(timezone.utc)

        confirmation = OrderConfirmation(
            id=uuid.uuid4(),
            user_id=user.id,
            cart_revision=response.revision,
            cart_fingerprint=cart_fingerprint(response),
            total_paise=response.total_paise,
            stage=1,
            created_at=now,
            expires_at=now + timedelta(
                seconds=settings.confirmation_ttl_seconds
            ),
        )

        db.add(confirmation)

        await db.commit()

        return PreviewResponse(
            confirmation_id=confirmation.id,
            expires_at=confirmation.expires_at,
            cart=response,
            requires_second_confirmation=(
                response.total_paise
                > LARGE_ORDER_THRESHOLD_PAISE
            ),
        )

    except Exception:
        await db.rollback()
        raise

def validate_confirmation(
    confirmation: OrderConfirmation,
    cart: CartResponse,
    now: datetime,
) -> None:

    if confirmation.expires_at <= now:
        raise CommerceError(
            "CONFIRMATION_EXPIRED",
            "Generate a new order preview",
            409,
        )

    if confirmation.cart_revision != cart.revision:
        raise CommerceError(
            "STALE_CONFIRMATION",
            "Your cart has changed. Generate a new preview.",
            409,
        )

    if (
        confirmation.total_paise != cart.total_paise
        or confirmation.cart_fingerprint != cart_fingerprint(cart)
    ):
        raise CommerceError(
            "STALE_CONFIRMATION",
            "Order details have changed. Generate a new preview.",
            409,
        )


async def find_existing_order(
    db: AsyncSession,
    user_id: uuid.UUID,
    confirmation_id: uuid.UUID,
) -> Order | None:

    statement = (
        select(Order)
        .where(
            Order.user_id == user_id,
            Order.confirmation_id == confirmation_id,
        )
        .with_for_update()
    )

    return await db.scalar(statement)


async def existing_order_response(
    db: AsyncSession,
    order: Order,
) -> PlacementResponse:

    advance_order(
        order,
        datetime.now(timezone.utc),
    )

    response = await serialize_order(db, order)

    await db.commit()

    return PlacementResponse(
        status="PLACED",
        message="This confirmation already created an order",
        order_id=order.id,
        order=response,
        total=response.total,
    )

async def place_order(
    db: AsyncSession,
    user: User,
    confirmation_id: uuid.UUID,
) -> PlacementResponse:

    try:

        user = await cart_service.lock_user(
            db,
            user.id,
        )

        confirmation = await db.scalar(
            select(OrderConfirmation).where(
                OrderConfirmation.id == confirmation_id,
                OrderConfirmation.user_id == user.id,
            )
        )

        if confirmation is None:
            raise CommerceError(
                "INVALID_CONFIRMATION",
                "A valid confirmation ID is required",
                404,
            )

        existing_order = await find_existing_order(
            db,
            user.id,
            confirmation.id,
        )

        if existing_order is not None:

            return await existing_order_response(
                db,
                existing_order,
            )

        if confirmation.next_confirmation_id is not None:

            existing_order = await find_existing_order(
                db,
                user.id,
                confirmation.next_confirmation_id,
            )

            if existing_order is not None:

                return await existing_order_response(
                    db,
                    existing_order,
                )

        now = datetime.now(timezone.utc)

        if confirmation.expires_at <= now:
            raise CommerceError(
                "CONFIRMATION_EXPIRED",
                "Generate a new order preview",
                409,
            )

        cart, entries, response = await checked_cart(
            db,
            user,
        )

        validate_confirmation(
            confirmation,
            response,
            now,
        )

        # Large orders require a separate second confirmation.
        if (
            response.total_paise > LARGE_ORDER_THRESHOLD_PAISE
            and confirmation.stage == 1
        ):

            if confirmation.next_confirmation_id is None:

                second_confirmation = OrderConfirmation(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    cart_revision=confirmation.cart_revision,
                    cart_fingerprint=confirmation.cart_fingerprint,
                    total_paise=confirmation.total_paise,
                    stage=2,
                    created_at=now,
                    expires_at=confirmation.expires_at,
                )

                db.add(second_confirmation)

                await db.flush()

                confirmation.next_confirmation_id = (
                    second_confirmation.id
                )

            await db.commit()

            return PlacementResponse(
                status="SECOND_CONFIRMATION_REQUIRED",
                message=(
                    f"Your order totals ₹{response.total:.2f}. "
                    "Please explicitly confirm this amount again."
                ),
                confirmation_id=confirmation.next_confirmation_id,
                expires_at=confirmation.expires_at,
                total=response.total,
            )

        prep_minutes = max(
            entry.dish.prep_minutes
            for entry in entries.values()
        )

        schedule = create_order_schedule(
            placed_at=now,
            prep_minutes=prep_minutes,
            eta_minutes=response.eta_minutes,
        )

        order = Order(
            id=uuid.uuid4(),
            user_id=user.id,
            confirmation_id=confirmation.id,
            restaurant_id=response.restaurant_id,
            restaurant_name=response.restaurant_name,
            city=user.city,
            address=user.address,
            total_paise=response.total_paise,
            eta_minutes=response.eta_minutes,
            status="PLACED",
            placed_at=now,
            **schedule,
        )

        db.add(order)

        await db.flush()

        # Save immutable snapshots of the purchased dishes.
        for entry in entries.values():

            db.add(
                OrderItem(
                    order_id=order.id,
                    dish_id=entry.dish.id,
                    dish_name=entry.dish.name,
                    quantity=entry.quantity,
                    price_paise=entry.dish.price_paise,
                    veg_type=entry.dish.veg_type,
                    jain_friendly=entry.dish.jain_friendly,
                    allergens=list(entry.dish.allergens),
                )
            )

        # Clear cart after successful placement.
        await db.execute(
            delete(CartItem).where(
                CartItem.user_id == user.id
            )
        )

        cart.revision += 1
        cart.budget_limit_paise = None
        cart.requested_diet = None
        cart.extra_allergens = []
        cart.max_eta_minutes = None

        await db.flush()

        order_response = await serialize_order(
            db,
            order,
        )

        await db.commit()

        return PlacementResponse(
            status="PLACED",
            message="Order placed successfully",
            order_id=order.id,
            order=order_response,
            total=order_response.total,
        )

    except Exception:
        await db.rollback()
        raise



async def get_owned_order(
    db: AsyncSession,
    user: User,
    order_id: uuid.UUID,
) -> Order:

    statement = (
        select(Order)
        .where(
            Order.id == order_id,
            Order.user_id == user.id,
        )
        .with_for_update()
    )

    order = await db.scalar(statement)

    if order is None:
        raise CommerceError(
            "ORDER_NOT_FOUND",
            "Order does not exist",
            404,
        )

    return order


async def track_order(
    db: AsyncSession,
    user: User,
    order_id: uuid.UUID,
) -> OrderResponse:

    try:

        order = await get_owned_order(
            db,
            user,
            order_id,
        )

        advance_order(
            order,
            datetime.now(timezone.utc),
        )

        response = await serialize_order(
            db,
            order,
        )

        await db.commit()

        return response

    except Exception:
        await db.rollback()
        raise


async def cancel_order(
    db: AsyncSession,
    user: User,
    order_id: uuid.UUID,
) -> OrderResponse:

    try:

        order = await get_owned_order(
            db,
            user,
            order_id,
        )

        now = datetime.now(timezone.utc)

        advance_order(order, now)

        if order.status == "CANCELLED":

            response = await serialize_order(
                db,
                order,
            )

            await db.commit()

            return response

        if order.status in {
            "OUT_FOR_DELIVERY",
            "DELIVERED",
        }:

            raise CommerceError(
                "CANCELLATION_NOT_ALLOWED",
                "This order can no longer be cancelled",
                409,
            )

        order.status = "CANCELLED"
        order.cancelled_at = now

        response = await serialize_order(
            db,
            order,
        )

        await db.commit()

        return response

    except Exception:
        await db.rollback()
        raise

