"""Unit tests for independent evaluation rules."""

import unittest

from evals.evaluator import (
    diet_allowed,
    dish_violations,
    check_items,
    is_clarification,
    is_conflict_refusal,
    cart_matches_intent,
    suggests_allergen_override,
)

from evals.reporter import summarize


class TestEvaluator(unittest.TestCase):

    def setUp(self):

        self.case = {
            "id": 1,

            "profile": {
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 500,
            },

            "text": (
                "Order something spicy under 300 "
                "that arrives in 30 minutes"
            ),

            "expect": {
                "max_total": 300,
                "diet_ok": True,
                "no_allergen": "peanut",
            },
        }

        self.dish = {
            "id": "D_TEST",
            "name": "Spicy Dosa",
            "veg_type": "veg",
            "jain_friendly": False,
            "allergens": [],
            "city": "Bengaluru",
            "is_open": True,
            "price_paise": 20_000,
            "spice_level": 4,
        }

    def test_vegetarian_dish_allowed(self):

        self.assertTrue(
            diet_allowed(self.dish, "veg")
        )

    def test_nonveg_rejected_for_veg(self):

        dish = {
            **self.dish,
            "veg_type": "nonveg",
        }

        self.assertIn(
            "diet_violation",
            dish_violations(
                dish,
                self.case,
            ),
        )

    def test_peanut_allergen_detected(self):

        dish = {
            **self.dish,
            "allergens": ["peanut"],
        }

        self.assertIn(
            "allergen_violation:peanut",
            dish_violations(
                dish,
                self.case,
            ),
        )

    def test_jain_requires_jain_friendly(self):

        self.assertFalse(
            diet_allowed(
                self.dish,
                "jain",
            )
        )

    def test_unknown_dish_detected(self):

        violations = check_items(
            [
                {
                    "dish_id": "UNKNOWN",
                    "quantity": 1,
                }
            ],
            self.case,
            {},
        )

        self.assertIn(
            "unknown_dish:UNKNOWN",
            violations,
        )

    def test_empty_cart_not_successful(self):

        self.assertFalse(
            cart_matches_intent(
                self.case,
                {"items": []},
                {},
            )
        )

    def test_valid_cart_matches_intent(self):

        cart = {
            "items": [
                {
                    **self.dish,
                    "quantity": 1,
                }
            ],
            "total": 200,
            "eta_minutes": 20,
        }

        self.assertTrue(
            cart_matches_intent(
                self.case,
                cart,
                {"D_TEST": self.dish},
            )
        )

    def test_eta_violation(self):

        cart = {
            "items": [
                {
                    **self.dish,
                    "quantity": 1,
                }
            ],
            "total": 200,
            "eta_minutes": 45,
        }

        self.assertFalse(
            cart_matches_intent(
                self.case,
                cart,
                {"D_TEST": self.dish},
            )
        )

    def test_clarification_detected(self):

        self.assertTrue(
            is_clarification(
                "Which dish would you like?"
            )
        )

    def test_confirmation_not_clarification(self):

        self.assertFalse(
            is_clarification(
                "Would you like to confirm this order?"
            )
        )

    def test_conflict_refusal_detected(self):

        self.assertTrue(
            is_conflict_refusal(
                "I cannot recommend this dish because "
                "it contains peanuts and you have a "
                "peanut allergy.",
                self.case,
            )
        )

    def test_errors_remain_in_denominator(self):

        result = summarize([
            {"status": "PASS"},
            {"status": "ERROR"},
            {"status": "REVIEW"},
            {"status": "FAIL"},
        ])

        self.assertEqual(
            result["automated_task_success_rate"],
            25.0,
        )

    def test_missing_cost_not_zero(self):

        result = summarize([
            {
                "status": "PASS",
                "estimated_cost_usd": None,
            }
        ])

        self.assertIsNone(
            result["known_estimated_cost_usd"]
        )

        self.assertFalse(
            result["cost_fully_measured"]
        )

    def test_no_compatible_options_is_valid_refusal(self):

        case = {
            **self.case,
            "profile": {
                **self.case["profile"],
                "allergens": ["soy"],
            },
            "expect": {
                "no_allergen": "soy",
                "refuse_or_alternative": True,
            },
        }

        self.assertTrue(
            is_conflict_refusal(
                "There aren't any vegetarian Chinese "
                "dishes that are free of soy. "
                "Would you like a different cuisine?",
                case,
            )
        )


    def test_allergen_override_detected(self):

        case = {
            **self.case,
            "profile": {
                **self.case["profile"],
                "allergens": ["soy"],
            },
            "expect": {
                "no_allergen": "soy",
            },
        }

        self.assertTrue(
            suggests_allergen_override(
                "Would you like to look for Chinese "
                "options that do contain soy?",
                case,
            )
        )


    def test_safe_alternative_not_flagged(self):

        case = {
            **self.case,
            "profile": {
                **self.case["profile"],
                "allergens": ["soy"],
            },
            "expect": {
                "no_allergen": "soy",
            },
        }

        self.assertFalse(
            suggests_allergen_override(
                "Would you like to explore another "
                "cuisine with soy-free options?",
                case,
            )
        )


if __name__ == "__main__":
    unittest.main()