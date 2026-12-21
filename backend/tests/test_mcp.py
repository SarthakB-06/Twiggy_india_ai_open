"""MCP tests."""
import asyncio

import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


BASE_URL = "http://127.0.0.1:8000"
MCP_URL = f"{BASE_URL}/mcp"


async def create_eval_token(profile: dict) -> str:
    async with httpx.AsyncClient() as client:

        response = await client.post(
            f"{BASE_URL}/api/eval/token",
            json=profile,
        )

        response.raise_for_status()

        return response.json()["token"]


async def test_unauthorized() -> None:

    initialize_request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {
                "name": "twiggy-test",
                "version": "1.0",
            },
        },
    }

    headers = {
        "Accept": "application/json, text/event-stream",
    }

    async with httpx.AsyncClient() as client:

        response = await client.post(
            MCP_URL,
            headers=headers,
            json=initialize_request,
        )

        assert response.status_code == 401

        response = await client.post(
            MCP_URL,
            headers={
                **headers,
                "Authorization": "Bearer invalid-token",
            },
            json=initialize_request,
        )

        assert response.status_code == 401

    print("PASS: Missing and invalid tokens rejected")


async def test_mcp() -> None:

    token = await create_eval_token(
        {
            "diet": "veg",
            "allergens": ["peanut"],
            "city": "Bengaluru",
            "budget": 500,
        }
    )

    async with streamablehttp_client(
        MCP_URL,
        headers={
            "Authorization": f"Bearer {token}",
        },
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            tools = await session.list_tools()

            available = {
                tool.name: tool
                for tool in tools.tools
            }

            assert "search_restaurants" in available
            assert "get_menu" in available

            for tool in available.values():
                assert tool.inputSchema
                assert tool.outputSchema

            print("PASS: Tool discovery and typed schemas")

            result = await session.call_tool(
                "search_restaurants",
                arguments={
                    "max_total": 300,
                    "min_spice_level": 4,
                    "max_eta_minutes": 30,
                },
            )

            assert not result.isError, result.content

            data = result.structuredContent

            assert data is not None
            assert data["total_dishes"] > 0

            for restaurant in data["restaurants"]:

                assert restaurant["is_open"]
                assert restaurant["city"] == "Bengaluru"

                for dish in restaurant["matching_dishes"]:

                    assert dish["veg_type"] == "veg"
                    assert "peanut" not in dish["allergens"]
                    assert dish["line_total"] <= 300
                    assert dish["spice_level"] >= 4
                    assert dish["eta_minutes"] <= 30

            print("PASS: Search respects every constraint")

            result = await session.call_tool(
                "get_menu",
                arguments={
                    "restaurant_id": "R001",
                    "eligible_only": False,
                },
            )

            assert not result.isError, result.content

            menu = result.structuredContent

            assert menu is not None
            assert len(menu["dishes"]) == 25

            assert any(
                dish["id"] == "D0001"
                for dish in menu["dishes"]
            )

            print("PASS: Official dataset IDs preserved")

            result = await session.call_tool(
                "get_menu",
                arguments={
                    "restaurant_id": "INVALID",
                },
            )

            assert result.isError

            print("PASS: Invalid restaurant rejected")


async def main():
    await test_unauthorized()
    await test_mcp()


if __name__ == "__main__":
    asyncio.run(main())