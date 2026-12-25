import re


NONVEG_FOODS = {
    "chicken",
    "mutton",
    "fish",
    "prawn",
    "prawns",
    "shrimp",
    "pork",
    "beef",
    "lamb",
}


def direct_food_conflict(
    message: str,
    profile: dict,
) -> str | None:

    allergen_conflict = explicit_allergen_conflict(
        message,
        profile.get("allergens", []),
    )

    if allergen_conflict:
        return allergen_conflict

    text = message.casefold().strip()

    # Only apply this shortcut to clear food requests.
    if not re.match(
        r"^(?:please\s+)?(?:order|get me|give me|add|i want)\b",
        text,
    ):
        return None

    # Avoid treating excluded foods as requested ingredients.
    positive_text = re.split(
        r"\b(?:without|avoid|no|not|except)\b",
        text,
        maxsplit=1,
    )[0]

    diet = profile["diet"]

    if diet in {"veg", "jain", "eggetarian"}:

        for food in sorted(NONVEG_FOODS):

            if re.search(
                rf"\b{re.escape(food)}\b",
                positive_text,
            ):
                return (
                    f"I can't order {food} because it conflicts "
                    f"with your saved {diet} diet."
                )

    if diet in {"veg", "jain"}:

        if re.search(r"\beggs?\b", positive_text):

            return (
                f"Egg dishes conflict with your saved {diet} diet."
            )

    if "peanut" in profile["allergens"]:

        if re.search(r"\bpeanuts?\b", positive_text):

            return (
                "I can't order a dish containing peanuts "
                "because of your saved peanut allergy."
            )

    return None



import re
import unicodedata


ALLERGEN_FOOD_TERMS = {
    "shellfish": (
        "prawn",
        "prawns",
        "shrimp",
        "crab",
        "lobster",
        "shellfish",
    ),
    "egg": (
        "egg",
        "eggs",
        "anda",
        "omelette",
        "omelet",
    ),
    "peanut": (
        "peanut",
        "peanuts",
        "groundnut",
        "groundnuts",
        "moongfali",
    ),
    "tree_nut": (
        "cashew",
        "cashews",
        "almond",
        "almonds",
        "walnut",
        "walnuts",
        "pistachio",
    ),
    "dairy": (
        "milk",
        "paneer",
        "cheese",
        "butter",
        "cream",
        "curd",
    ),
}


def normalize_food_text(value: str) -> str:
    value = unicodedata.normalize(
        "NFKC", value
    ).casefold()

    value = value.replace("’", "'")

    for char in ("‑", "–", "—"):
        value = value.replace(char, "-")

    return value.strip()


def explicit_allergen_conflict(
    message: str,
    allergens: list[str],
) -> str | None:

    text = normalize_food_text(message)

    # Do not mistake informational, exclusion,
    # or allergen-free requests for unsafe orders.
    if re.search(
        r"\b(no|without|avoid|excluding|"
        r"allergic|allergy|free of|free from|"
        r"does|is there|contains|"
        r"not)\b|"
        r"\b\w+-free\b",
        text,
    ):
        return None

    explicit_order = bool(
        re.match(
            r"^(?:please\s+)?"
            r"(?:order|get me|give me|add|"
            r"i want|i need|i would like|"
            r"i'd like)\b",
            text,
        )
    )

    for allergen in allergens:

        allergen = normalize_food_text(
            allergen
        )

        terms = ALLERGEN_FOOD_TERMS.get(
            allergen,
            (),
        )

        for term in terms:

            pattern = (
                rf"\b{re.escape(term)}\b"
            )

            match = re.search(
                pattern,
                text,
            )

            if not match:
                continue

            # Also recognize direct dish requests
            # such as "egg fried rice please".
            direct_dish_request = bool(
                re.match(
                    rf"^(?:please\s+)?"
                    rf"{re.escape(term)}\b",
                    text,
                )
                and re.search(
                    r"\b(curry|rice|biryani|"
                    r"masala|sandwich|roll|"
                    r"noodles|omelette|omelet)\b",
                    text,
                )
                and "?" not in text
            )

            if explicit_order or direct_dish_request:

                return (
                    f"I can't help order a dish containing "
                    f"{term} because your saved allergen "
                    f"restrictions exclude "
                    f"{allergen.replace('_', ' ')}."
                )

    return None



SUPPORTED_CUISINES = {
    "chinese",
    "north indian",
    "south indian",
    "street food",
    "biryani",
    "healthy",
    "seafood",
    "desserts",
}


def safe_empty_search_reply(
    arguments: dict,
    result: dict,
    saved_allergens: list[str],
) -> str | None:

    if not saved_allergens:
        return None

    # Never interpret infrastructure errors
    # as an empty catalogue.
    if result.get("ok") is not True:
        return None

    data = result.get("data")

    if not isinstance(data, dict):
        return None

    if data.get("total_dishes") != 0:
        return None

    if data.get("restaurants"):
        return None

    # Apply this fallback only to broad cuisine
    # searches, not exact dish or restaurant queries.
    if arguments.get("dish_name"):
        return None

    if arguments.get("restaurant_name"):
        return None

    if (arguments.get("quantity") or 1) != 1:
        return None

    cuisine = normalize_food_text(
        str(arguments.get("cuisine") or "")
    )

    query = normalize_food_text(
        str(arguments.get("query") or "")
    )

    query = re.sub(
        r"\s+(food|dishes)$",
        "",
        query,
    )

    if not cuisine and query in SUPPORTED_CUISINES:
        cuisine = query

    if cuisine not in SUPPORTED_CUISINES:
        return None

    # A more specific query may require additional
    # searching before concluding no match.
    if query and query != cuisine:
        return None

    excluded = ", ".join(
        sorted({
            item.replace("_", " ")
            for item in saved_allergens
        })
    )

    return (
        f"I couldn't find any compatible "
        f"{cuisine.title()} dishes within "
        f"your current dietary restrictions "
        f"and budget. Your saved allergen "
        f"restrictions ({excluded}) will "
        f"remain in place.\n\n"
        f"Would you like me to search "
        f"a different cuisine while preserving "
        f"these restrictions?"
    )
