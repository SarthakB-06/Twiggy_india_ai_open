"""Dish database models."""
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.restaurant import Restaurant


class Dish(Base):
    __tablename__ = "dishes"

    __table_args__ = (
        CheckConstraint(
            "veg_type IN ('veg', 'egg', 'nonveg')",
            name="ck_dish_veg_type",
        ),
        CheckConstraint(
            "spice_level BETWEEN 0 AND 5",
            name="ck_dish_spice_level",
        ),
        CheckConstraint(
            "price_paise > 0",
            name="ck_dish_price",
        ),
        CheckConstraint(
            "prep_minutes > 0",
            name="ck_dish_prep_time",
        ),
        CheckConstraint(
            "rating >= 0 AND rating <= 5",
            name="ck_dish_rating",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(10),
        primary_key=True,
    )

    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id"),
        index=True,
    )

    name: Mapped[str] = mapped_column(String(150))

    veg_type: Mapped[str] = mapped_column(String(10))
    jain_friendly: Mapped[bool] = mapped_column(Boolean)

    spice_level: Mapped[int] = mapped_column(Integer)

    allergens: Mapped[list[str]] = mapped_column(
        ARRAY(String),
        default=list,
    )

    price_paise: Mapped[int] = mapped_column(Integer)
    prep_minutes: Mapped[int] = mapped_column(Integer)
    rating: Mapped[float] = mapped_column(Float)

    restaurant: Mapped["Restaurant"] = relationship(
        back_populates="dishes",
        lazy="raise",
    )
