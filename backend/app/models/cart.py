"""Cart database models."""
import uuid

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Cart(Base):
    __tablename__ = "carts"

    __table_args__ = (
        CheckConstraint(
            "revision >= 0",
            name="ck_cart_revision",
        ),
        CheckConstraint(
            "budget_limit_paise IS NULL OR budget_limit_paise > 0",
            name="ck_cart_budget",
        ),
        CheckConstraint(
            "requested_diet IS NULL OR "
            "requested_diet IN ('veg', 'jain', 'eggetarian', 'nonveg')",
            name="ck_cart_diet",
        ),
        CheckConstraint(
            "max_eta_minutes IS NULL OR max_eta_minutes > 0",
            name="ck_cart_eta",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    revision: Mapped[int] = mapped_column(
        BigInteger,
        default=0,
    )

    budget_limit_paise: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    requested_diet: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    extra_allergens: Mapped[list[str]] = mapped_column(
        ARRAY(String),
        default=list,
    )

    max_eta_minutes: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )


class CartItem(Base):
    __tablename__ = "cart_items"

    __table_args__ = (
        CheckConstraint(
            "quantity BETWEEN 1 AND 100",
            name="ck_cart_item_quantity",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("carts.user_id", ondelete="CASCADE"),
        primary_key=True,
    )

    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id"),
        primary_key=True,
    )

    quantity: Mapped[int] = mapped_column(Integer)