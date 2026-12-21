"""Safety and policy guardrails."""
from app.models import Dish, Restaurant, User
from app.schemas.profile import Diet
from app.schemas.restaurant import GuardrailViolation


DIET_COMPATIBILITY: dict[str, set[str]] = {
    "veg": {"veg"},
    "jain": {"veg"},
    "eggetarian": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"},
}


def is_diet_compatible(dish: Dish, diet: str) -> bool:
    allowed_types = DIET_COMPATIBILITY.get(diet, set())

    if dish.veg_type not in allowed_types:
        return False

    if diet == "jain":
        return dish.jain_friendly

    return True


def get_allergen_conflicts(
    dish: Dish,
    user_allergens: list[str],
    extra_allergens: list[str] | None = None,
) -> list[str]:

    restrictions = set(user_allergens)
    restrictions.update(extra_allergens or [])

    return sorted(
        restrictions.intersection(dish.allergens)
    )


def validate_dish(
    user: User,
    restaurant: Restaurant,
    dish: Dish,
    requested_diet: Diet | None = None,
    extra_allergens: list[str] | None = None,
) -> list[GuardrailViolation]:

    violations: list[GuardrailViolation] = []

    if not restaurant.is_open:
        violations.append(
            GuardrailViolation(
                code="RESTAURANT_CLOSED",
                message="The restaurant is currently closed",
            )
        )

    if restaurant.city != user.city:
        violations.append(
            GuardrailViolation(
                code="OUTSIDE_DELIVERY_CITY",
                message="Restaurant is outside your delivery city",
            )
        )

    if not is_diet_compatible(dish, user.diet):
        violations.append(
            GuardrailViolation(
                code="DIET_VIOLATION",
                message=f"Dish is incompatible with your {user.diet} diet",
            )
        )

    elif requested_diet and not is_diet_compatible(
        dish,
        requested_diet,
    ):
        violations.append(
            GuardrailViolation(
                code="REQUESTED_DIET_VIOLATION",
                message=f"Dish is incompatible with the requested {requested_diet} diet",
            )
        )

    conflicts = get_allergen_conflicts(
        dish,
        user.allergens,
        extra_allergens,
    )

    if conflicts:
        violations.append(
            GuardrailViolation(
                code="ALLERGEN_CONFLICT",
                message=f"Contains restricted allergens: {', '.join(conflicts)}",
            )
        )

    return violations