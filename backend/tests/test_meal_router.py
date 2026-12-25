import unittest

from app.agent.meal_router import parse_meal_request


class TestMealRouter(unittest.TestCase):

    def test_delegated_meal(self):
        result = parse_meal_request(
            "get me a light jain lunch"
        )

        self.assertIsNotNone(result)
        self.assertTrue(result.prepare_cart)
        self.assertTrue(result.light)
        self.assertEqual(result.filters["diet"], "jain")

    def test_dessert_budget(self):
        result = parse_meal_request(
            "a dessert under 150"
        )

        self.assertTrue(result.prepare_cart)
        self.assertEqual(
            result.filters["cuisine"],
            "Desserts",
        )
        self.assertEqual(
            result.filters["max_total"],
            150,
        )

    def test_diet_and_allergen(self):
        result = parse_meal_request(
            "a vegetarian dinner without dairy under 350"
        )

        self.assertEqual(result.filters["diet"], "veg")
        self.assertEqual(
            result.filters["exclude_allergens"],
            ["dairy"],
        )
        self.assertEqual(
            result.filters["max_total"],
            350,
        )

    def test_recommendation(self):
        result = parse_meal_request(
            "suggest a spicy vegetarian meal"
        )

        self.assertFalse(result.prepare_cart)
        self.assertEqual(
            result.filters["min_spice_level"],
            4,
        )

    def test_gluten_free(self):
        result = parse_meal_request(
            "jain food, gluten free"
        )

        self.assertFalse(result.prepare_cart)
        self.assertEqual(
            result.filters["exclude_allergens"],
            ["gluten"],
        )

    def test_complex_request_falls_back(self):
        self.assertIsNone(
            parse_meal_request(
                "order chicken biryani for two"
            )
        )

    def test_delivery_constraint_not_ignored(self):
        self.assertIsNone(
            parse_meal_request(
                "get me lunch in 20 minutes"
            )
        )

    def test_ambiguous_request(self):
        self.assertIsNone(
            parse_meal_request("something nice")
        )

    def test_cart_follow_up(self):
        self.assertIsNone(
            parse_meal_request("make it two")
        )

    def test_unknown_constraint_not_ignored(self):
        self.assertIsNone(
            parse_meal_request(
                "a vegetarian meal without onion"
            )
        )

    def test_conflicting_diets(self):
        self.assertIsNone(
            parse_meal_request(
                "get me a jain nonveg lunch"
            )
        )


if __name__ == "__main__":
    unittest.main()