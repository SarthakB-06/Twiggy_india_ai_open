"""Restaurant schemas."""
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)

from app.schemas.profile import Diet, normalize_allergen_list


class SearchFilters(BaseModel):
    query: str | None = Field(default=None, max_length=150)

    restaurant_name: str | None = Field(
        default=None,
        max_length=150,
    )

    dish_name: str | None = Field(
        default=None,
        max_length=150,
    )

    cuisine: str | None = Field(default=None, max_length=100)

    diet: Diet | None = None

    exclude_allergens: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    max_price: Decimal | None = Field(
        default=None,
        gt=0,
        le=1_000_000,
        decimal_places=2,
    )

    max_total: Decimal | None = Field(
        default=None,
        gt=0,
        le=1_000_000,
        decimal_places=2,
    )

    quantity: int = Field(default=1, ge=1, le=100)

    min_rating: float | None = Field(
        default=None,
        ge=0,
        le=5,
    )

    min_spice_level: int | None = Field(
        default=None,
        ge=0,
        le=5,
    )

    max_spice_level: int | None = Field(
        default=None,
        ge=0,
        le=5,
    )

    max_eta_minutes: int | None = Field(
        default=None,
        gt=0,
    )

    sort_by: Literal["rating", "price", "eta"] = "rating"

    limit: int = Field(default=5, ge=1, le=20)

    dishes_per_restaurant: int = Field(
        default=3,
        ge=1,
        le=25,
    )

    @field_validator("exclude_allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str]) -> list[str]:
        return normalize_allergen_list(values)

    @model_validator(mode="after")
    def validate_spice_range(self):
        if (
            self.min_spice_level is not None
            and self.max_spice_level is not None
            and self.min_spice_level > self.max_spice_level
        ):
            raise ValueError("Invalid spice level range")

        return self


class GuardrailViolation(BaseModel):
    code: str
    message: str


class DishResponse(BaseModel):
    id: str
    restaurant_id: str
    name: str

    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[str]

    price: float
    quantity: int
    line_total: float

    rating: float
    prep_minutes: int
    eta_minutes: int | None

    eligible: bool
    violations: list[GuardrailViolation]


class RestaurantResponse(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str

    rating: float
    price_band: int
    is_open: bool
    open_hours: str

    distance_km: float | None


class RestaurantMatch(RestaurantResponse):
    matching_dishes: list[DishResponse]
    match_count: int


class SearchResponse(BaseModel):
    restaurants: list[RestaurantMatch]

    total_restaurants: int
    total_dishes: int

    applied_max_total: float


class MenuResponse(BaseModel):
    restaurant: RestaurantResponse
    dishes: list[DishResponse]