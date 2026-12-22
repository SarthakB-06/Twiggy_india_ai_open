"""Simulation helpers."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.config import settings
from app.database import AsyncSessionLocal
from app.models import Order


logger = logging.getLogger(__name__)


TERMINAL_STATUSES = {
    "DELIVERED",
    "CANCELLED",
}


def create_order_schedule(
    placed_at: datetime,
    prep_minutes: int,
    eta_minutes: int,
) -> dict[str, datetime]:

    scale = settings.order_simulation_seconds_per_minute

    accepted_at = placed_at + timedelta(seconds=2)

    preparing_at = accepted_at + timedelta(seconds=2)

    out_for_delivery_at = preparing_at + timedelta(
        seconds=max(1, prep_minutes * scale)
    )

    travel_minutes = max(
        0,
        eta_minutes - prep_minutes,
    )

    delivered_at = out_for_delivery_at + timedelta(
        seconds=max(2, travel_minutes * scale)
    )

    return {
        "accepted_at": accepted_at,
        "preparing_at": preparing_at,
        "out_for_delivery_at": out_for_delivery_at,
        "delivered_at": delivered_at,
    }


def get_scheduled_events(
    order: Order,
) -> list[tuple[str, datetime]]:

    return [
        ("PLACED", order.placed_at),
        ("ACCEPTED", order.accepted_at),
        ("PREPARING", order.preparing_at),
        ("OUT_FOR_DELIVERY", order.out_for_delivery_at),
        ("DELIVERED", order.delivered_at),
    ]


def advance_order(
    order: Order,
    now: datetime,
) -> None:

    if order.status in TERMINAL_STATUSES:
        return

    for status, timestamp in get_scheduled_events(order):

        if now >= timestamp:
            order.status = status

        else:
            break


async def run_order_simulator() -> None:

    while True:

        try:

            async with AsyncSessionLocal() as db:

                async with db.begin():

                    statement = (
                        select(Order)
                        .where(
                            Order.status.not_in(
                                TERMINAL_STATUSES
                            )
                        )
                        .with_for_update(skip_locked=True)
                    )

                    orders = await db.scalars(statement)

                    now = datetime.now(timezone.utc)

                    for order in orders.all():
                        advance_order(order, now)

        except Exception:
            logger.exception("Order simulator failed")

        await asyncio.sleep(1)