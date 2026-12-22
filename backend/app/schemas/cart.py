"""Cart schemas."""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.profile import Diet, normalize_allergen_list
from app.schemas.restaurant import (
    DishResponse,
    GuardrailViolation,
)


CartOperation = Literal[
    "add",
    "set_quantity",
    "remove",
    "replace",
    "clear",
    "set_budget",
]


class CartMutation(BaseModel):
    operation: CartOperation = "add"

    dish_id: str | None = None
    replacement_dish_id: str | None = None

    quantity: int | None = Field(
        default=None,
        ge=1,
        le=100,
    )

    diet: Diet | None = None

    exclude_allergens: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    max_total: Decimal | None = Field(
        default=None,
        gt=0,
        le=1_000_000,
        decimal_places=2,
    )

    max_eta_minutes: int | None = Field(
        default=None,
        gt=0,
    )

    @field_validator("exclude_allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str]) -> list[str]:
        return normalize_allergen_list(values)


class CartResponse(BaseModel):
    revision: int

    restaurant_id: str | None
    restaurant_name: str | None

    items: list[DishResponse]

    total: float
    total_paise: int

    budget: float
    budget_paise: int

    item_count: int

    requested_diet: Diet | None
    exclude_allergens: list[str]

    max_eta_minutes: int | None
    eta_minutes: int | None

    violations: list[GuardrailViolation]

    can_checkout: bool