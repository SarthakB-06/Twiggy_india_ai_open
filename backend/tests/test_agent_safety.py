import unittest

from app.agent.safety import (
    explicit_allergen_conflict,
    safe_empty_search_reply,
)


class TestAgentSafety(unittest.TestCase):

    def setUp(self):

        self.empty_result = {
            "ok": True,
            "data": {
                "restaurants": [],
                "total_dishes": 0,
            },
        }

    def test_prawn_shellfish_conflict(self):

        self.assertIsNotNone(
            explicit_allergen_conflict(
                "I want prawn curry",
                ["shellfish"],
            )
        )

    def test_egg_fried_rice_conflict(self):

        self.assertIsNotNone(
            explicit_allergen_conflict(
                "egg fried rice please",
                ["egg"],
            )
        )

    def test_peanut_conflict(self):

        self.assertIsNotNone(
            explicit_allergen_conflict(
                "Order chicken with peanuts",
                ["peanut"],
            )
        )

    def test_safe_negated_request(self):

        self.assertIsNone(
            explicit_allergen_conflict(
                "Order something without peanuts",
                ["peanut"],
            )
        )

    def test_allergen_free_request(self):

        self.assertIsNone(
            explicit_allergen_conflict(
                "Order egg-free fried rice",
                ["egg"],
            )
        )

    def test_no_profile_conflict(self):

        self.assertIsNone(
            explicit_allergen_conflict(
                "Order prawn curry",
                [],
            )
        )

    def test_empty_chinese_search(self):

        reply = safe_empty_search_reply(
            {
                "cuisine": "Chinese",
                "exclude_allergens": ["soy"],
            },
            self.empty_result,
            ["soy"],
        )

        self.assertIsNotNone(reply)
        self.assertIn("soy", reply)

    def test_empty_query_search(self):

        self.assertIsNotNone(
            safe_empty_search_reply(
                {"query": "Chinese food"},
                self.empty_result,
                ["soy"],
            )
        )

    def test_exact_dish_search_not_interrupted(self):

        self.assertIsNone(
            safe_empty_search_reply(
                {
                    "cuisine": "Biryani",
                    "dish_name": "Paneer Biryani",
                },
                self.empty_result,
                ["peanut"],
            )
        )

    def test_large_quantity_search_not_interrupted(self):

        self.assertIsNone(
            safe_empty_search_reply(
                {
                    "cuisine": "Chinese",
                    "quantity": 10,
                },
                self.empty_result,
                ["soy"],
            )
        )

    def test_tool_failure_not_treated_as_empty(self):

        self.assertIsNone(
            safe_empty_search_reply(
                {"cuisine": "Chinese"},
                {
                    "ok": False,
                    "error": "MCP connection failed",
                },
                ["soy"],
            )
        )

    def test_successful_search_continues(self):

        self.assertIsNone(
            safe_empty_search_reply(
                {"cuisine": "Chinese"},
                {
                    "ok": True,
                    "data": {
                        "restaurants": [
                            {"id": "R001"}
                        ],
                        "total_dishes": 5,
                    },
                },
                ["soy"],
            )
        )


if __name__ == "__main__":
    unittest.main()