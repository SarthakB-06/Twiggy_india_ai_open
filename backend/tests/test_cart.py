"""Cart tests."""
import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from tests.test_mcp import create_eval_token, MCP_URL


async def run_cart_test() -> None:

    profile = {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Bengaluru",
        "budget": 500,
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

            empty = await session.call_tool(
                "view_cart",
                {},
            )

            assert not empty.isError
            assert empty.structuredContent["items"] == []

            added = await session.call_tool(
                "add_to_cart",
                {
                    "dish_id": "D0001",
                    "quantity": 1,
                },
            )

            assert not added.isError, added.content

            cart = added.structuredContent

            assert cart["total"] == 343
            assert cart["revision"] == 1

            print("PASS: Dish added")

            rejected = await session.call_tool(
                "add_to_cart",
                {
                    "operation": "set_quantity",
                    "dish_id": "D0001",
                    "quantity": 2,
                },
            )

            assert rejected.isError

            print("PASS: Budget violation rejected")

            after_failure = await session.call_tool(
                "view_cart",
                {},
            )

            cart = after_failure.structuredContent

            assert cart["total"] == 343
            assert cart["items"][0]["quantity"] == 1
            assert cart["revision"] == 1

            print("PASS: Failed mutation preserves cart state")

            invalid_swap = await session.call_tool(
                "add_to_cart",
                {
                    "operation": "replace",
                    "dish_id": "D0001",
                    "replacement_dish_id": "INVALID",
                },
            )

            assert invalid_swap.isError

            after_swap = await session.call_tool(
                "view_cart",
                {},
            )

            assert after_swap.structuredContent["revision"] == 1
            assert after_swap.structuredContent["items"][0]["id"] == "D0001"

            print("PASS: Failed replacement preserves original item")

    second_token = await create_eval_token(profile)

    async with streamablehttp_client(
        MCP_URL,
        headers={
            "Authorization": f"Bearer {second_token}",
        },
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            result = await session.call_tool(
                "view_cart",
                {},
            )

            assert not result.isError
            assert result.structuredContent["items"] == []

            print("PASS: Cart isolation")

    jain_token = await create_eval_token(
        {
            **profile,
            "diet": "jain",
        }
    )

    async with streamablehttp_client(
        MCP_URL,
        headers={
            "Authorization": f"Bearer {jain_token}",
        },
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            result = await session.call_tool(
                "add_to_cart",
                {
                    "dish_id": "D0001",
                    "quantity": 1,
                },
            )

            assert result.isError

            print("PASS: Jain diet violation rejected")


if __name__ == "__main__":
    asyncio.run(run_cart_test())