"""Deterministic routing for simple, structured meal requests."""

import re
from dataclasses import dataclass
from typing import Any

from app.agent.graph import (
    TurnContext,
    traced_tool_call,
    format_preview,
    compact_dish
)


DIETS = {
    "veg": "veg",
    "vegetarian": "veg",
    "jain": "jain",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "eggetarian": "eggetarian",
}

ALLERGENS = {
    "dairy": "dairy",
    "gluten": "gluten",
    "soy": "soy",
    "egg": "egg",
    "eggs": "egg",
    "peanut": "peanut",
    "peanuts": "peanut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "tree_nut": "tree_nut",
    "shellfish": "shellfish",
}

ORDER_VERBS = {
    "order",
    "order me",
    "get me",
    "bring me",
    "give me",
    "i want",
    "i need",
    "i would like",
}

LIGHT_MEAL_TERMS = (
    "idli",
    "upma",
    "khichdi",
    "salad",
    "sprouts",
    "soup",
    "poha",
    "medu vada",
)

MAIN_MEAL_TERMS = (
    "rice",
    "biryani",
    "khichdi",
    "thali",
    "dosa",
    "curry",
    "masala",
    "paratha",
    "noodles",
    "bhature",
    "bowl",
)

REQUEST_PATTERN = re.compile(
    r"(?:(?P<verb>"
    r"i would like|i want|i need|order me|order|"
    r"get me|bring me|give me|recommend me|recommend|"
    r"suggest me|suggest|show me|find me"
    r")\s+)?"
    r"(?:(?P<article>a|an|some)\s+)?"
    r"(?P<modifiers>"
    r"(?:(?:light|mild|spicy|vegetarian|veg|jain|"
    r"nonveg|non-veg|eggetarian)\s+)*"
    r")"
    r"(?P<meal>"
    r"breakfast|lunch|dinner|meal|food|snack|snacks|"
    r"dessert|desserts"
    r")\b"
    r"(?P<tail>.*)"
)

ALLERGEN_PATTERN = "|".join(
    re.escape(name)
    for name in sorted(ALLERGENS, key=len, reverse=True)
)


@dataclass
class MealRequest:
    meal: str
    prepare_cart: bool
    light: bool
    filters: dict[str, Any]


def parse_meal_request(message: str) -> MealRequest | None:
    """Handle only requests whose complete meaning we understand."""

    text = message.casefold().strip()

    # Questions and uncertain requests stay with the LLM.
    if "?" in text:
        return None

    text = text.rstrip(".!")
    text = re.sub(r"[\s,]+", " ", text)
    text = re.sub(r"^please\s+", "", text)

    match = REQUEST_PATTERN.fullmatch(text)

    if not match:
        return None

    verb = match.group("verb")
    article = match.group("article")
    meal = match.group("meal")
    modifiers = match.group("modifiers").split()
    tail = match.group("tail").strip()

    filters: dict[str, Any] = {}
    excluded: set[str] = set()

    diets = {
        DIETS[word]
        for word in modifiers
        if word in DIETS
    }

    # Conflicting diet requests need clarification.
    if len(diets) > 1:
        return None

    if diets:
        filters["diet"] = diets.pop()

    if "mild" in modifiers and "spicy" in modifiers:
        return None

    if "mild" in modifiers:
        filters["max_spice_level"] = 2

    if "spicy" in modifiers:
        filters["min_spice_level"] = 4

    # Consume every remaining constraint.
    # Never silently ignore an unfamiliar modifier.
    while tail:
        budget_match = re.match(
            r"(?:under|below|within|up to|at most|"
            r"budget(?: of)?)\s+"
            r"(?:₹\s*|rs\.?\s*|inr\s*)?"
            r"(\d+(?:\.\d{1,2})?)"
            r"(?:\s+(?:rupees|inr|rs))?"
            r"(?=\s|$)",
            tail,
        )

        if budget_match:
            amount = float(budget_match.group(1))

            if not 0 < amount <= 1_000_000:
                return None

            filters["max_total"] = min(
                filters.get("max_total", amount),
                amount,
            )

            tail = tail[budget_match.end():].strip()
            continue

        exclusion_match = re.match(
            rf"(?:without|no|avoid|excluding)\s+"
            rf"({ALLERGEN_PATTERN})(?=\s|$)",
            tail,
        )

        if not exclusion_match:
            exclusion_match = re.match(
                rf"({ALLERGEN_PATTERN})[- ]free(?=\s|$)",
                tail,
            )

        if exclusion_match:
            excluded.add(
                ALLERGENS[exclusion_match.group(1)]
            )

            tail = tail[exclusion_match.end():].strip()
            continue

        if tail.startswith("and "):
            tail = tail[4:].strip()
            if not tail:
                return None
            continue

        # Unknown dish names, quantities, ETA constraints,
        # cuisines, negations, etc. go to the existing agent.
        return None

    if excluded:
        filters["exclude_allergens"] = sorted(excluded)

    if meal in {"dessert", "desserts"}:
        filters["cuisine"] = "Desserts"

    if meal == "food" and not modifiers and not filters:
        return None

    prepare_cart = (
        verb in ORDER_VERBS
        or (
            verb is None
            and article in {"a", "an"}
            and meal not in {"food", "desserts", "snacks"}
        )
    )

    return MealRequest(
        meal=meal,
        prepare_cart=prepare_cart,
        light="light" in modifiers,
        filters=filters,
    )


def meal_rank(
    request: MealRequest,
    dish: dict,
) -> tuple:
    """Rank eligible results without inventing nutritional claims."""

    name = dish["name"].casefold()

    if request.light:
        relevant = any(
            term in name
            for term in LIGHT_MEAL_TERMS
        )

    elif request.meal in {"lunch", "dinner", "meal"}:
        relevant = any(
            term in name
            for term in MAIN_MEAL_TERMS
        )

    elif request.meal == "breakfast":
        relevant = any(
            term in name
            for term in LIGHT_MEAL_TERMS
        )

    else:
        relevant = True

    return (
        not relevant,
        dish.get("eta_minutes")
        if dish.get("eta_minutes") is not None
        else float("inf"),
        -dish.get("rating", 0),
        dish["price"],
        dish["id"],
    )


async def try_meal_route(
    context: TurnContext,
    current_cart: dict,
) -> str | None:

    request = parse_meal_request(context.user_message)

    if request is None:
        return None

    # Never override an existing cart or retained constraints.
    if (
        current_cart.get("items")
        or current_cart.get("requested_diet")
        or current_cart.get("exclude_allergens")
        or current_cart.get("max_eta_minutes")
    ):
        return None

    budget = float(current_cart["budget"])

    filters = dict(request.filters)

    filters["max_total"] = min(
        budget,
        float(filters.get("max_total", budget)),
    )

    result = await traced_tool_call(
        context,
        "search_restaurants",
        {
            **filters,
            "quantity": 1,
            "sort_by": "rating",
            "limit": 8,
            "dishes_per_restaurant": 5,
        },
    )

    if not result["ok"]:
        return (
            "I couldn't search the catalogue right now. "
            "Please try again."
        )

    data = result["data"]


    candidates = [
        (restaurant, dish)
        for restaurant in data["restaurants"]
        for dish in restaurant["matching_dishes"]
        if dish["eligible"]
    ]

    if not candidates:
        return (
            f"I couldn't find a compatible {request.meal} "
            f"within your current budget of "
            f"₹{filters['max_total']:.2f}. "
            "Your dietary and allergen restrictions remain "
            "in place. Would you like to explore another "
            "type of food?"
        )

    candidates.sort(
        key=lambda pair: meal_rank(request, pair[1])
    )

    context.recent_dishes = [
        {
            **compact_dish(dish),
            "restaurant_name": restaurant["name"],
        }
        for restaurant, dish in candidates[:5]
    ]

    if not request.prepare_cart:
        lines = [
            "Here are some compatible options from the catalogue:",
            "",
        ]

        for restaurant, dish in candidates[:5]:
            eta = dish.get("eta_minutes")
            eta_text = (
                f"{eta} minutes"
                if eta is not None
                else "unavailable"
            )

            lines.append(
                f"- **{dish['name']}** from "
                f"{restaurant['name']} — "
                f"₹{dish['price']:.2f}, ETA: {eta_text}"
            )

        lines.extend([
            "",
            "Which dish would you like me to add to your cart?",
        ])

        return "\n".join(lines)

    # Select only an eligible dish returned by MCP.
    _, dish = candidates[0]

    mutation = {
        "operation": "add",
        "dish_id": dish["id"],
        "quantity": 1,
        "max_total": filters["max_total"],
    }

    for field in (
        "diet",
        "exclude_allergens",
        "max_eta_minutes",
    ):
        if field in filters:
            mutation[field] = filters[field]

    cart_result = await traced_tool_call(
        context,
        "add_to_cart",
        mutation,
    )

    if not cart_result["ok"]:
        return (
            "I found a suitable option, but couldn't add "
            "it to your cart. No order has been placed."
        )

    preview = await traced_tool_call(
        context,
        "preview_order",
        {},
    )

    if not preview["ok"]:
        return (
            "I've added the dish to your cart, but couldn't "
            "generate a checkout preview. "
            "No order has been placed."
        )

    preview_data = preview["data"]

    # Reuse exactly the same confirmation protocol as LangGraph.
    context.pending = {
        "kind": "order",
        "stage": 1,
        "confirmation_id": preview_data["confirmation_id"],
        "total": preview_data["cart"]["total"],
        "cart_revision": preview_data["cart"]["revision"],
    }

    return format_preview(preview_data)