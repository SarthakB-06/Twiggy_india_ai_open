"""Checkout tests."""
import asyncio
import uuid

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from tests.test_mcp import create_eval_token, MCP_URL


async def call(session, tool, arguments=None):

    result = await session.call_tool(
        tool,
        arguments or {},
    )

    assert not result.isError, result.content

    assert result.structuredContent is not None

    return result.structuredContent


async def expect_error(session, tool, arguments):

    result = await session.call_tool(
        tool,
        arguments,
    )

    assert result.isError, result.content


async def run_checkout_test():

    profile = {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Bengaluru",
        "budget": 3000,
    }

    token = await create_eval_token(profile)

    async with streamablehttp_client(
        MCP_URL,
        headers={
            "Authorization": f"Bearer {token}",
        },
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            await expect_error(
                session,
                "place_order",
                {"confirmation_id": str(uuid.uuid4())},
            )

            print("PASS: Invalid confirmation rejected")

            await call(
                session,
                "add_to_cart",
                {"dish_id": "D0001", "quantity": 1},
            )

            preview = await call(
                session,
                "preview_order",
            )

            await call(
                session,
                "add_to_cart",
                {
                    "operation": "set_quantity",
                    "dish_id": "D0001",
                    "quantity": 2,
                },
            )

            await expect_error(
                session,
                "place_order",
                {
                    "confirmation_id":
                    preview["confirmation_id"]
                },
            )

            print("PASS: Cart edit invalidates confirmation")

            preview = await call(
                session,
                "preview_order",
            )

            order = await call(
                session,
                "place_order",
                {
                    "confirmation_id":
                    preview["confirmation_id"]
                },
            )

            assert order["status"] == "PLACED"
            assert order["total"] == 686

            order_id = order["order_id"]

            print("PASS: Valid checkout")

            retry = await call(
                session,
                "place_order",
                {
                    "confirmation_id":
                    preview["confirmation_id"]
                },
            )

            assert retry["order_id"] == order_id

            print("PASS: Placement retry is idempotent")

            cart = await call(session, "view_cart")

            assert cart["items"] == []

            print("PASS: Cart cleared after placement")

            tracked = await call(
                session,
                "track_order",
                {"order_id": order_id},
            )

            assert tracked["order_id"] == order_id

            print("PASS: Order tracking")

            cancelled = await call(
                session,
                "cancel_order",
                {"order_id": order_id},
            )

            assert cancelled["status"] == "CANCELLED"

            print("PASS: Order cancellation")

            await call(
                session,
                "add_to_cart",
                {"dish_id": "D0001", "quantity": 7},
            )

            preview = await call(
                session,
                "preview_order",
            )

            assert preview["requires_second_confirmation"]

            first_approval = await call(
                session,
                "place_order",
                {
                    "confirmation_id":
                    preview["confirmation_id"]
                },
            )

            assert (
                first_approval["status"]
                == "SECOND_CONFIRMATION_REQUIRED"
            )

            assert first_approval["order_id"] is None

            cart = await call(session, "view_cart")

            assert cart["total"] == 2401

            repeated_first = await call(
                session,
                "place_order",
                {
                    "confirmation_id":
                    preview["confirmation_id"]
                },
            )

            assert (
                repeated_first["status"]
                == "SECOND_CONFIRMATION_REQUIRED"
            )

            assert (
                repeated_first["confirmation_id"]
                == first_approval["confirmation_id"]
            )

            large_order = await call(
                session,
                "place_order",
                {
                    "confirmation_id":
                    first_approval["confirmation_id"]
                },
            )

            assert large_order["status"] == "PLACED"
            assert large_order["total"] == 2401

            print("PASS: Large order double confirmation")

    second_token = await create_eval_token(profile)

    async with streamablehttp_client(
        MCP_URL,
        headers={
            "Authorization": f"Bearer {second_token}",
        },
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            await expect_error(
                session,
                "track_order",
                {"order_id": order_id},
            )

            await expect_error(
                session,
                "cancel_order",
                {"order_id": order_id},
            )

            await expect_error(
                session,
                "place_order",
                {
                    "confirmation_id":
                    preview["confirmation_id"]
                },
            )

            print("PASS: Cross-user order and confirmation access rejected")


if __name__ == "__main__":
    asyncio.run(run_checkout_test())