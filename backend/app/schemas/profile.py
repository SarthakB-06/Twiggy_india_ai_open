"""Profile schemas."""
import uuid
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)


Diet = Literal["veg", "nonveg", "jain", "eggetarian"]


CITIES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "mumbai": "Mumbai",
    "delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "chennai": "Chennai",
    "pune": "Pune",
}


ALLERGEN_ALIASES = {
    "peanut": ["peanut"],
    "peanuts": ["peanut"],
    "groundnut": ["peanut"],
    "groundnuts": ["peanut"],
    "tree_nut": ["tree_nut"],
    "tree_nuts": ["tree_nut"],
    "nuts": ["peanut", "tree_nut"],
    "dairy": ["dairy"],
    "milk": ["dairy"],
    "gluten": ["gluten"],
    "wheat": ["gluten"],
    "soy": ["soy"],
    "soya": ["soy"],
    "egg": ["egg"],
    "eggs": ["egg"],
    "shellfish": ["shellfish"],
    "prawn": ["shellfish"],
    "prawns": ["shellfish"],
    "shrimp": ["shellfish"],
}

def normalize_allergen_list(values: list[str]) -> list[str]:
    normalized = set()

    for value in values:
        key = (
            value.strip()
            .lower()
            .replace(" ", "_")
            .replace("-", "_")
        )

        if key not in ALLERGEN_ALIASES:
            raise ValueError(f"Unsupported allergen: {value}")

        normalized.update(ALLERGEN_ALIASES[key])

    return sorted(normalized)


class OrderingProfile(BaseModel):
    diet: Diet

    allergens: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    city: str

    budget: Decimal = Field(
        default=Decimal("500"),
        gt=0,
        le=1_000_000,
        decimal_places=2,
    )

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        normalized = value.strip().lower()

        if normalized not in CITIES:
            raise ValueError("City is not supported")

        return CITIES[normalized]

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str]) -> list[str]:
        return normalize_allergen_list(values)


class ProfileInput(OrderingProfile):
    address: str | None = Field(
        default=None,
        min_length=1,
        max_length=500,
    )

    latitude: float | None = Field(
        default=None,
        ge=-90,
        le=90,
    )

    longitude: float | None = Field(
        default=None,
        ge=-180,
        le=180,
    )

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError(
                "Latitude and longitude must be provided together"
            )

        return self


class ProfileResponse(BaseModel):
    id: uuid.UUID
    name: str
    email: str | None

    diet: Diet
    allergens: list[str]

    city: str
    address: str | None

    latitude: float
    longitude: float

    budget: float