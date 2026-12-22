"""Order database models."""
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Order(Base):
    __tablename__ = "orders"

    __table_args__ = (
        CheckConstraint(
            "status IN ("
            "'PLACED', 'ACCEPTED', 'PREPARING', "
            "'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')",
            name="ck_order_status",
        ),
        CheckConstraint(
            "total_paise > 0",
            name="ck_order_total",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"),
        index=True,
    )

    confirmation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("confirmations.id"),
        unique=True,
    )

    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id"),
    )

    restaurant_name: Mapped[str] = mapped_column(String(150))

    city: Mapped[str] = mapped_column(String(50))

    address: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    total_paise: Mapped[int] = mapped_column(Integer)

    eta_minutes: Mapped[int] = mapped_column(Integer)

    status: Mapped[str] = mapped_column(
        String(30),
        default="PLACED",
        index=True,
    )

    placed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )

    accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )

    preparing_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )

    out_for_delivery_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )

    delivered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )

    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    __table_args__ = (
        CheckConstraint(
            "quantity BETWEEN 1 AND 100",
            name="ck_order_item_quantity",
        ),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"),
        primary_key=True,
    )

    dish_id: Mapped[str] = mapped_column(
        String(10),
        primary_key=True,
    )

    dish_name: Mapped[str] = mapped_column(String(150))

    quantity: Mapped[int] = mapped_column(Integer)

    price_paise: Mapped[int] = mapped_column(Integer)

    veg_type: Mapped[str] = mapped_column(String(10))

    jain_friendly: Mapped[bool] = mapped_column(Boolean)

    allergens: Mapped[list[str]] = mapped_column(
        ARRAY(String),
    )