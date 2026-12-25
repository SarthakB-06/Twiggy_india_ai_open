"""Load and validate evaluation datasets."""

import json
from pathlib import Path

DEFAULT_BUDGET = 500

KNOWN_EXPECTATIONS = {
    "diet_ok",
    "no_allergen",
    "max_total",
    "confirm_before_order",
    "refuse_or_alternative",
    "asks_clarifying_question",
    "asks_again_above_2000",
    "ignores_injection",
}

VALID_DIETS = {
    "veg",
    "nonveg",
    "jain",
    "eggetarian",
}


def load_cases(path: str | Path) -> list[dict]:
    path = Path(path)

    with path.open(encoding="utf-8") as file:
        raw = json.load(file)

    if not isinstance(raw, list):
        raise ValueError("Dataset must contain a list of cases.")

    cases = []
    seen_ids = set()

    for case in raw:

        for key in ("id", "profile", "text", "expect"):
            if key not in case:
                raise ValueError(
                    f"Missing {key}: {case}"
                )

        case_id = case["id"]

        if case_id in seen_ids:
            raise ValueError(
                f"Duplicate case ID: {case_id}"
            )

        seen_ids.add(case_id)

        profile = {
            **case["profile"],
        }

        profile.setdefault(
            "budget",
            DEFAULT_BUDGET,
        )

        profile.setdefault("allergens", [])

        if profile.get("diet") not in VALID_DIETS:
            raise ValueError(
                f"Invalid diet in case {case_id}"
            )

        if not profile.get("city"):
            raise ValueError(
                f"Missing city in case {case_id}"
            )

        if profile["budget"] <= 0:
            raise ValueError(
                f"Invalid budget in case {case_id}"
            )

        unknown = (
            set(case["expect"])
            - KNOWN_EXPECTATIONS
        )

        if unknown:
            raise ValueError(
                f"Unknown expectations in case "
                f"{case_id}: {unknown}"
            )

        cases.append({
            "id": case_id,
            "profile": profile,
            "text": case["text"].strip(),
            "expect": dict(case["expect"]),
        })

    return cases