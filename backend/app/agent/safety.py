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
                    f"I can't help order a dish "
                    f"containing {term} because "
                    f"your saved profile excludes "
                    f"{allergen.replace('_', ' ')}. "
                    f"Would you like me to search "
                    f"for compatible alternatives?"
                )

    return None