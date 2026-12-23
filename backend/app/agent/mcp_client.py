"""MCP client integration."""
from contextlib import asynccontextmanager

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.config import settings

@asynccontextmanager
async def connect_mcp(token: str):

    async with streamablehttp_client(
        settings.genie_mcp_url,
        headers={
            "Authorization": f"Bearer {token}",
        },
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            yield session

async def discover_tools(
    session: ClientSession,
) -> list[dict]:

    result = await session.list_tools()

    tools = []

    for tool in result.tools:

        # Order placement is handled by application code.
        if tool.name == "place_order":
            continue

        tools.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.inputSchema,
            },
        })

    return tools

async def execute_tool(
    session: ClientSession,
    name: str,
    arguments: dict,
) -> dict:

    result = await session.call_tool(
        name,
        arguments,
    )

    if result.isError:

        messages = [
            block.text
            for block in result.content
            if getattr(block, "type", None) == "text"
        ]

        return {
            "ok": False,
            "error": " ".join(messages) or "Tool execution failed",
        }

    return {
        "ok": True,
        "data": result.structuredContent,
    }