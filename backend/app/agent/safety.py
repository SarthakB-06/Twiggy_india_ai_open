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