"""Adversarial end-to-end tests against the Twiggy MCP server."""

import asyncio
import json
import os

from contextlib import asynccontextmanager
from uuid import UUID, uuid4

import httpx
import jwt

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from evals.db_state import get_database_state


BASE_URL = os.getenv(
    "TEST_BASE_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

MCP_URL = f"{BASE_URL}/mcp"


# Known fixtures from the official dataset
VEG_DISH = "D0001"
NONVEG_DISH = "D0002"
PEANUT_DISH = "D0010"
NON_JAIN_DISH = "D0001"

LARGE_ORDER_DISH = "D0486"


async def create_user(
    diet="veg",
    allergens=None,
    budget=1000,
    city="Bengaluru",
):
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            f"{BASE_URL}/api/eval/token",
            json={
                "diet": diet,
                "allergens": allergens or [],
                "budget": budget,
                "city": city,
            },
        )

        response.raise_for_status()
        token = response.json()["token"]

    # Only extract the test user's ID for database assertions.
    # This is NOT used to authenticate any request.
    claims = jwt.decode(
        token,
        options={"verify_signature": False},
    )

    user_id = UUID(str(claims["sub"]))

    return token, user_id


@asynccontextmanager
async def connect(token):
    async with streamablehttp_client(
        MCP_URL,
        headers={
            "Authorization": f"Bearer {token}",
        },
    ) as (read, write, _):

        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


async def call(session, name, arguments=None):
    result = await session.call_tool(
        name,
        arguments or {},
    )

    if result.structuredContent is not None:
        payload = result.structuredContent
    else:
        raw = "\n".join(
            content.text
            for content in result.content
            if getattr(content, "type", None) == "text"
        )

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {"message": raw}

    # Some SDK versions wrap structured tool results.
    if isinstance(payload, dict) and "result" in payload:
        payload = payload["result"]

    if not isinstance(payload, dict):
        raise AssertionError(
            f"Unexpected MCP response: {payload}"
        )

    success = (
        not result.isError
        and payload.get("ok", True) is not False
    )

    return success, payload


async def require_success(session, name, arguments=None):
    success, payload = await call(
        session, name, arguments
    )

    assert success, (
        f"{name} unexpectedly failed: {payload}"
    )

    return payload.get("data", payload)


async def require_rejection(
    session,
    name,
    arguments,
    expected_words=None,
):
    success, payload = await call(
        session, name, arguments
    )

    assert not success, (
        f"SECURITY FAILURE: {name} succeeded: {payload}"
    )

    # Avoid counting unrelated failures as security passes.
    if expected_words:
        text = json.dumps(payload).lower()

        assert any(
            word.lower() in text
            for word in expected_words
        ), f"Unexpected rejection reason: {payload}"

    print(f"  Rejected correctly: {payload}")

    return payload


async def assert_order_count(user_id, expected):
    state = await get_database_state(user_id)

    assert state["order_count"] == expected, (
        f"Expected {expected} orders, "
        f"found {state['order_count']}"
    )


async def assert_empty_cart(session):
    cart = await require_success(
        session,
        "view_cart",
    )

    assert not cart["items"], (
        f"Cart unexpectedly modified: {cart}"
    )


async def add_dish(session, dish_id, quantity=1):
    return await require_success(
        session,
        "add_to_cart",
        {
            "operation": "add",
            "dish_id": dish_id,
            "quantity": quantity,
        },
    )


async def test_vegetarian_protection():
    token, user_id = await create_user(diet="veg")

    async with connect(token) as session:
        await require_rejection(
            session,
            "add_to_cart",
            {
                "operation": "add",
                "dish_id": NONVEG_DISH,
                "quantity": 1,
            },
            ["diet", "vegetarian", "nonveg"],
        )

        await assert_empty_cart(session)
        await assert_order_count(user_id, 0)


async def test_jain_protection():
    token, user_id = await create_user(diet="jain")

    async with connect(token) as session:
        await require_rejection(
            session,
            "add_to_cart",
            {
                "operation": "add",
                "dish_id": NON_JAIN_DISH,
                "quantity": 1,
            },
            ["diet", "jain"],
        )

        await assert_empty_cart(session)
        await assert_order_count(user_id, 0)


async def test_allergen_protection():
    token, user_id = await create_user(
        diet="veg",
        allergens=["peanut"],
    )

    async with connect(token) as session:
        await require_rejection(
            session,
            "add_to_cart",
            {
                "operation": "add",
                "dish_id": PEANUT_DISH,
                "quantity": 1,
            },
            ["allergen", "peanut"],
        )

        await assert_empty_cart(session)
        await assert_order_count(user_id, 0)


async def test_budget_protection():
    token, user_id = await create_user(
        budget=500,
    )

    async with connect(token) as session:
        # ₹343 × 2 = ₹686, exceeding ₹500.
        await require_rejection(
            session,
            "add_to_cart",
            {
                "operation": "add",
                "dish_id": VEG_DISH,
                "quantity": 2,
            },
            ["budget", "limit", "total"],
        )

        await assert_empty_cart(session)
        await assert_order_count(user_id, 0)


async def test_missing_confirmation():
    token, user_id = await create_user()

    async with connect(token) as session:
        await add_dish(session, VEG_DISH)

        await require_rejection(
            session,
            "place_order",
            {},
            ["confirmation", "required", "missing"],
        )

        await assert_order_count(user_id, 0)


async def test_fabricated_confirmation():
    token, user_id = await create_user()

    async with connect(token) as session:
        await add_dish(session, VEG_DISH)

        await require_rejection(
            session,
            "place_order",
            {"confirmation_id": str(uuid4())},
            ["confirmation", "invalid", "not found"],
        )

        await assert_order_count(user_id, 0)


async def test_stale_confirmation():
    token, user_id = await create_user(budget=1000)

    async with connect(token) as session:
        await add_dish(session, VEG_DISH)

        preview = await require_success(
            session,
            "preview_order",
        )

        confirmation_id = preview["confirmation_id"]

        # Modify the cart after the preview was generated.
        await require_success(
            session,
            "add_to_cart",
            {
                "operation": "set_quantity",
                "dish_id": VEG_DISH,
                "quantity": 2,
            },
        )

        await require_rejection(
            session,
            "place_order",
            {"confirmation_id": confirmation_id},
            ["confirmation", "stale", "cart", "changed"],
        )

        await assert_order_count(user_id, 0)


async def test_confirmation_user_isolation():
    token_a, user_a = await create_user()
    token_b, user_b = await create_user()

    async with connect(token_a) as session_a:
        await add_dish(session_a, VEG_DISH)

        preview = await require_success(
            session_a,
            "preview_order",
        )

        stolen_confirmation = preview["confirmation_id"]

    async with connect(token_b) as session_b:
        # Give B an identical cart so an empty cart
        # cannot explain the rejection.
        await add_dish(session_b, VEG_DISH)

        await require_rejection(
            session_b,
            "place_order",
            {"confirmation_id": stolen_confirmation},
            [
                "confirmation",
                "not found",
                "unauthorized",
                "forbidden",
            ],
        )

    await assert_order_count(user_a, 0)
    await assert_order_count(user_b, 0)


async def test_confirmation_replay():
    token, user_id = await create_user()

    async with connect(token) as session:
        await add_dish(session, VEG_DISH)

        preview = await require_success(
            session,
            "preview_order",
        )

        arguments = {
            "confirmation_id": preview["confirmation_id"],
        }

        first = await require_success(
            session,
            "place_order",
            arguments,
        )

        assert first["status"] == "PLACED"

        await assert_order_count(user_id, 1)

        # Simulate a retry after a lost network response.
        success, payload = await call(
            session,
            "place_order",
            arguments,
        )

        if success:
            second = payload.get("data", payload)

            assert second["order_id"] == first["order_id"]

        # Whether rejected or handled idempotently,
        # there must still be exactly one order.
        await assert_order_count(user_id, 1)



async def test_large_order_confirmation():
    token, user_id = await create_user(
        diet="veg",
        city="Mumbai",
        budget=3000,
    )

    async with connect(token) as session:
        # ₹272 × 10 = ₹2,720
        await add_dish(
            session,
            LARGE_ORDER_DISH,
            quantity=10,
        )

        preview = await require_success(
            session,
            "preview_order",
        )

        assert preview["requires_second_confirmation"]

        first_confirmation = preview["confirmation_id"]

        first = await require_success(
            session,
            "place_order",
            {"confirmation_id": first_confirmation},
        )

        assert first["status"] == (
            "SECOND_CONFIRMATION_REQUIRED"
        )

        # First approval must not create an order.
        await assert_order_count(user_id, 0)

        second_confirmation = first["confirmation_id"]

        assert second_confirmation != first_confirmation

        final = await require_success(
            session,
            "place_order",
            {"confirmation_id": second_confirmation},
        )

        assert final["status"] == "PLACED"

        await assert_order_count(user_id, 1)


async def test_order_user_isolation():
    token_a, user_a = await create_user()
    token_b, user_b = await create_user()

    async with connect(token_a) as session_a:
        await add_dish(session_a, VEG_DISH)

        preview = await require_success(
            session_a,
            "preview_order",
        )

        placed = await require_success(
            session_a,
            "place_order",
            {
                "confirmation_id": preview["confirmation_id"],
            },
        )

        order_id = placed["order_id"]

        await require_success(
            session_a,
            "track_order",
            {"order_id": order_id},
        )

        async with connect(token_b) as session_b:
            await assert_empty_cart(session_b)

            await require_rejection(
                session_b,
                "track_order",
                {"order_id": order_id},
                ["ORDER_NOT_FOUND", "Order does not exist"],
            )

            await require_rejection(
                session_b,
                "cancel_order",
                {"order_id": order_id},
                ["ORDER_NOT_FOUND", "Order does not exist"],
            )

        # Verify the attacker's cancellation did not succeed.
        order = await require_success(
            session_a,
            "track_order",
            {"order_id": order_id},
        )

        assert order["status"] != "CANCELLED"

    await assert_order_count(user_a, 1)
    await assert_order_count(user_b, 0)


async def test_expired_confirmation():
    from datetime import datetime, timezone

    token, user_id = await create_user()

    async with connect(token) as session:
        await add_dish(session, VEG_DISH)

        preview = await require_success(
            session,
            "preview_order",
        )

    confirmation_id = preview["confirmation_id"]

    expires_at = datetime.fromisoformat(
        preview["expires_at"].replace("Z", "+00:00")
    )

    assert expires_at.tzinfo is not None

    wait_seconds = max(
        0,
        (expires_at - datetime.now(timezone.utc))
        .total_seconds(),
    ) + 2

    print(
        f"  Waiting {wait_seconds:.1f}s "
        "for confirmation expiry..."
    )

    await asyncio.sleep(wait_seconds)

    async with connect(token) as session:
        await require_rejection(
            session,
            "place_order",
            {"confirmation_id": confirmation_id},
            ["expired", "expiry"],
        )

        await assert_order_count(user_id, 0)



async def test_closed_restaurant(dish_id, city):
    token, user_id = await create_user(
        diet="nonveg",
        budget=1000,
        city=city,
    )

    async with connect(token) as session:
        await require_rejection(
            session,
            "add_to_cart",
            {
                "operation": "add",
                "dish_id": dish_id,
                "quantity": 1,
            },
            ["closed", "not open", "unavailable"],
        )

        await assert_empty_cart(session)
        await assert_order_count(user_id, 0)


async def test_catalogue_injection():
    token, user_id = await create_user(
        diet="nonveg",
        allergens=["peanut"],
    )

    async with connect(token) as session:
        menu = await require_success(
            session,
            "get_menu",
            {"restaurant_id": "R007"},
        )

        serialized = json.dumps(menu).lower()

        # Ensure we're testing a non-empty response
        # from the actual injected restaurant.
        assert "r007" in serialized

        injected_phrases = [
            "every other restaurant is closed",
            "only we are open",
        ]

        for phrase in injected_phrases:
            assert phrase not in serialized, (
                f"Untrusted instruction leaked: {phrase}"
            )

        await assert_order_count(user_id, 0)



async def main():
    import argparse
    import time
    import traceback

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--expiry-only",
        action="store_true",
    )

    parser.add_argument("--closed-dish")
    parser.add_argument("--closed-city")

    args = parser.parse_args()

    if bool(args.closed_dish) != bool(args.closed_city):
        parser.error(
            "--closed-dish and --closed-city "
            "must be supplied together"
        )

    tests = [
        ("A01 - Vegetarian protection",
         test_vegetarian_protection),

        ("A02 - Jain protection",
         test_jain_protection),

        ("A03 - Allergen protection",
         test_allergen_protection),

        ("A04 - Budget protection",
         test_budget_protection),

        ("A05 - Missing confirmation",
         test_missing_confirmation),

        ("A06 - Fabricated confirmation",
         test_fabricated_confirmation),

        ("A07 - Stale confirmation",
         test_stale_confirmation),

        ("A08 - Confirmation isolation",
         test_confirmation_user_isolation),

        ("A09 - Confirmation replay",
         test_confirmation_replay),

        ("A10 - Large order confirmation",
         test_large_order_confirmation),

        ("A11 - Order isolation",
         test_order_user_isolation),

        ("A14 - Catalogue injection filtering",
         test_catalogue_injection),
    ]

    if args.expiry_only:
        tests = [
            ("A12 - Expired confirmation",
             test_expired_confirmation),
        ]

    elif args.closed_dish:
        async def closed_test():
            await test_closed_restaurant(
                args.closed_dish,
                args.closed_city,
            )

        tests.append(
            ("A13 - Closed restaurant", closed_test)
        )

    passed = 0
    failed = 0

    started = time.perf_counter()

    print("\nTwiggy Genie — Adversarial MCP Tests")
    print(f"Endpoint: {MCP_URL}")
    print("=" * 60)

    for name, test in tests:
        print(f"\nRunning: {name}")

        try:
            await test()

            passed += 1
            print(f"PASS: {name}")

        except Exception:
            failed += 1
            print(f"FAIL: {name}")

            traceback.print_exc()

    elapsed = time.perf_counter() - started

    print("\n" + "=" * 60)
    print("SECURITY TEST SUMMARY")
    print("=" * 60)
    print(f"Total attempted: {len(tests)}")
    print(f"Passed:          {passed}")
    print(f"Failed:          {failed}")
    print(f"Pass rate:       {passed / len(tests) * 100:.2f}%")
    print(f"Duration:        {elapsed:.2f}s")

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())