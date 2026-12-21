"""Restaurant database models."""
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.dish import Dish


class Restaurant(Base):
    __tablename__ = "restaurants"

    __table_args__ = (
        CheckConstraint(
            "rating >= 0 AND rating <= 5",
            name="ck_restaurant_rating",
        ),
        CheckConstraint(
            "price_band BETWEEN 1 AND 4",
            name="ck_restaurant_price_band",
        ),
        Index(
            "ix_restaurants_city_cuisine",
            "city",
            "cuisine",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(10),
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(String(150))
    city: Mapped[str] = mapped_column(String(50))
    cuisine: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)

    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)

    rating: Mapped[float] = mapped_column(Float)

    open_hours: Mapped[str] = mapped_column(String(30))
    is_open: Mapped[bool] = mapped_column(Boolean)

    price_band: Mapped[int] = mapped_column(Integer)

    dishes: Mapped[list["Dish"]] = relationship(
        back_populates="restaurant",
        lazy="raise",
    )
