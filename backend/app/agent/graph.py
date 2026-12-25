"""Agent graph definition."""
import json
from typing import Any, Callable

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from mcp import ClientSession

from app.config import settings
from app.agent.state import GenieState, TurnMetrics
from app.agent.mcp_client import execute_tool
from app.schemas.cart import CartMutation

import asyncio
import re

from groq import RateLimitError

from app.agent.safety import safe_empty_search_reply
from dataclasses import field

class TurnContext:

    def __init__(
        self,
        session: ClientSession,
        emit: Callable[[str, dict], None],
        recent_dishes: list[dict],
        user_message: str,
        saved_allergens: list[str] = field(
            default_factory=list
        ),
    ):
        self.session = session

        self.emit = emit

        self.recent_dishes = recent_dishes

        self.user_message = user_message

        self.saved_allergens = saved_allergens

        self.pending: dict | None = None

        self.metrics: TurnMetrics = {
            "tool_calls": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "usage_complete": True,
        }

        self.streamed_reply = False

def create_model() -> ChatGroq:

    return ChatGroq(
        model=settings.genie_model,
        api_key=settings.groq_api_key,
        temperature=0,
        max_tokens=1000,
        timeout=30,
        max_retries=0,
    )

def record_usage(
    context: TurnContext,
    message: Any,
) -> None:

    usage = getattr(message, "usage_metadata", None)

    if usage is None:
        context.metrics["usage_complete"] = False
        return

    context.metrics["input_tokens"] += (
        usage.get("input_tokens", 0)
    )

    context.metrics["output_tokens"] += (
        usage.get("output_tokens", 0)
    )


BUDGET_PROPOSAL_TOOL = {
    "type": "function",
    "function": {
        "name": "propose_budget_change",
        "description": (
            "Ask the user to approve a new cart budget. "
            "Does not modify the cart."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "amount": {
                    "type": "number",
                    "description": "Proposed total budget in INR",
                },
                "reason": {
                    "type": "string",
                    "description": "Why the budget change is needed",
                },
            },
            "required": ["amount", "reason"],
        },
    },
}

async def traced_tool_call(
    context: TurnContext,
    name: str,
    arguments: dict,
) -> dict:

    context.metrics["tool_calls"] += 1

    context.emit(
        "tool_start",
        {
            "name": name,
            "arguments": arguments,
        },
    )

    result = await execute_tool(
        context.session,
        name,
        arguments,
    )

    context.emit(
        "tool_result",
        {
            "name": name,
            "success": result["ok"],
            "result": result,
        },
    )

    if result["ok"]:

        data = result["data"]

        if name in {"view_cart", "add_to_cart"}:
            context.emit("cart", data)

        elif name == "preview_order":
            context.emit("preview", data)

        elif name in {
            "place_order",
            "track_order",
            "cancel_order",
        }:
            context.emit("order", data)

    return result


def remember_dishes(
    context: TurnContext,
    name: str,
    data: dict,
) -> None:

    if name == "search_restaurants":

        context.recent_dishes = [
            {
                **compact_dish(dish),
                "restaurant_name": restaurant["name"],
            }
            for restaurant in data["restaurants"]
            for dish in restaurant["matching_dishes"]
        ][:10]

    elif name == "get_menu":

        context.recent_dishes = [
            {
                **compact_dish(dish),
                "restaurant_name": data["restaurant"]["name"],
            }
            for dish in data["dishes"]
            if dish["eligible"]
        ][:10]


def format_preview(data: dict) -> str:

    cart = data["cart"]

    lines = [
        "Here is your order preview:",
        "",
        f"Restaurant: {cart['restaurant_name']}",
    ]

    for item in cart["items"]:

        lines.append(
            f"- {item['quantity']} × {item['name']} "
            f"— ₹{item['line_total']:.2f}"
        )

    lines.extend([
        "",
        f"Total: ₹{cart['total']:.2f}",
        f"Estimated delivery: {cart['eta_minutes']} minutes",
        "",
        "Would you like to confirm this order? Reply yes to proceed.",
    ])

    if data["requires_second_confirmation"]:

        lines.append(
            "This order exceeds ₹2,000 and will require "
            "an additional confirmation."
        )

    return "\n".join(lines)


def build_graph(
    context: TurnContext,
    tools: list[dict],
):

    model = create_model()

    model_with_tools = model.bind_tools(
        tools + [BUDGET_PROPOSAL_TOOL]
    )

    allowed_tools = {
        tool["function"]["name"]
        for tool in tools
    }

    async def reason(state: GenieState):

        response = await invoke_with_retry(
            model_with_tools,
            state["messages"],
            context,
        )

        record_usage(context, response)

        return {
            "messages": [response],
            "steps": state["steps"] + 1,
        }

    def route_after_reason(state: GenieState):

        last = state["messages"][-1]

        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"

        return "respond"

    async def run_tools(state: GenieState):

        last = state["messages"][-1]

        results = []
        reply = ""
        stop = False

        for call in last.tool_calls:

            name = call["name"]
            arguments = call["args"]

            if stop:

                result = {
                    "ok": False,
                    "error": "Waiting for user approval",
                }

            elif (
                context.metrics["tool_calls"]
                >= settings.genie_max_tool_calls
            ):

                result = {
                    "ok": False,
                    "error": "Tool call limit reached",
                }

                stop = True

                reply = (
                    "I've reached the search limit for this turn. "
                    "Could you narrow down what you'd like to order?"
                )

            elif name == "propose_budget_change":

                try:
                    proposed = CartMutation(
                        operation="set_budget",
                        max_total=arguments["amount"],
                    )

                    amount = float(proposed.max_total)

                    context.pending = {
                        "kind": "budget",
                        "amount": amount,
                    }

                    reply = (
                        f"The proposed budget is ₹{amount:.2f}. "
                        f"{arguments.get('reason', '')} "
                        "Would you like to approve this budget? "
                        "Reply yes to proceed."
                    )

                    result = {
                        "ok": True,
                        "approval_required": True,
                    }

                    context.emit(
                        "budget_approval",
                        {"amount": amount},
                    )

                    stop = True

                except (ValueError, KeyError, TypeError):

                    result = {
                        "ok": False,
                        "error": "Invalid proposed budget",
                    }

            elif name not in allowed_tools:

                result = {
                    "ok": False,
                    "error": "Tool is not permitted",
                }

            elif (
                name == "add_to_cart"
                and arguments.get("operation") == "set_budget"
            ):

                result = {
                    "ok": False,
                    "error": (
                        "Use propose_budget_change and wait "
                        "for user approval."
                    ),
                }

            elif (
                name == "cancel_order"
                and not any(
                    phrase in context.user_message.casefold()
                    for phrase in (
                        "cancel my order",
                        "cancel the order",
                        "cancel order",
                        "order cancel",
                    )
                )
            ):

                result = {
                    "ok": False,
                    "error": "An explicit cancellation request is required",
                }

            else:

                if name == "search_restaurants":
                    arguments.setdefault("limit", 3)
                    arguments.setdefault("dishes_per_restaurant", 2)

                result = await traced_tool_call(
                    context,
                    name,
                    arguments,
                )

                if result["ok"]:

                    data = result["data"]

                    remember_dishes(
                        context,
                        name,
                        data,
                    )

                    if name == "preview_order":

                        context.pending = {
                            "kind": "order",
                            "stage": 1,
                            "confirmation_id":
                                data["confirmation_id"],
                            "total": data["cart"]["total"],
                            "cart_revision":
                                data["cart"]["revision"],
                        }

                        reply = format_preview(data)

                        stop = True

            results.append(
                ToolMessage(
                    name=name,
                    tool_call_id=call["id"],
                    content=json.dumps(
                        compact_tool_result(name, result),
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ),
                )
            )

            if name == "search_restaurants":

                fallback_reply = safe_empty_search_reply(
                    arguments=arguments,
                    result=result,
                    saved_allergens=context.saved_allergens,
                )

                if fallback_reply:

                    return {
                        "messages": results,
                        "reply": fallback_reply,
                        "stop": True,
                    }

        return {
            "messages": results,
            "reply": reply,
            "stop": stop,
        }

    def route_after_tools(state: GenieState):

        if state["stop"]:
            return END

        if state["steps"] >= settings.genie_max_steps:
            return "respond"

        return "reason"

    async def respond(state: GenieState):

        last = state["messages"][-1]

        if isinstance(last, AIMessage) and not last.tool_calls:

            if isinstance(last.content, str) and last.content.strip():

                reply = last.content.strip()

                placement_claim = re.search(
                    r"\b(?:your|the|this|new)\s+order\s+"
                    r"(?:has\s+been\s+|was\s+|is\s+)?"
                    r"(?:successfully\s+)?(?:placed|confirmed)"
                    r"\b",
                    reply,
                    re.IGNORECASE,
                )

                tracking_performed = any(
                    isinstance(message, ToolMessage)
                    and message.name == "track_order"
                    for message in state["messages"]
                )

                if placement_claim and not tracking_performed:

                    return {
                        "reply": (
                            "No new order has been placed. "
                            "Please review your cart and request "
                            "a checkout preview when you're ready."
                        )
                    }

                return {"reply": reply}

        return {
            "reply": (
                "I couldn't complete the request within this turn. "
                "Could you narrow down what you'd like?"
            )
        }

    graph = StateGraph(GenieState)

    graph.add_node("reason", reason)
    graph.add_node("tools", run_tools)
    graph.add_node("respond", respond)

    graph.add_edge(START, "reason")

    graph.add_conditional_edges(
        "reason",
        route_after_reason,
    )

    graph.add_conditional_edges(
        "tools",
        route_after_tools,
    )

    graph.add_edge("respond", END)

    return graph.compile()


def rate_limit_delay(
    error: RateLimitError,
    attempt: int,
) -> float:

    retry_after = error.response.headers.get("retry-after")

    if retry_after:

        try:
            return max(0.0, float(retry_after)) + 0.25

        except ValueError:
            pass

    match = re.search(
        r"try again in\s+([\d.]+)\s*(ms|s)",
        str(error),
        re.IGNORECASE,
    )

    if match:

        value = float(match.group(1))

        if match.group(2).lower() == "ms":
            value /= 1000

        return value + 0.25

    return 2 ** attempt


async def invoke_with_retry(
    model,
    messages,
    context: TurnContext,
):

    for attempt in range(3):

        try:

            return await model.ainvoke(messages)

        except RateLimitError as error:

            delay = rate_limit_delay(error, attempt)

            if attempt == 2 or delay > 60:
                raise

            context.emit(
                "status",
                {
                    "message": (
                        "Genie is temporarily rate limited. "
                        "Retrying shortly..."
                    ),
                },
            )

            await asyncio.sleep(delay)


def compact_dish(dish: dict) -> dict:

    return {
        "id": dish["id"],
        "name": dish["name"],
        "veg_type": dish["veg_type"],
        "jain_friendly": dish["jain_friendly"],
        "allergens": dish["allergens"],
        "spice_level": dish["spice_level"],
        "price": dish["price"],
        "quantity": dish.get("quantity", 1),
        "line_total": dish["line_total"],
        "eta_minutes": dish["eta_minutes"],
        "eligible": dish["eligible"],
    }


def compact_tool_result(
    name: str,
    result: dict,
) -> dict:

    if not result["ok"] or "data" not in result:
        return result

    data = result["data"]

    if name == "search_restaurants":

        return {
            "ok": True,
            "data": {
                "restaurants": [
                    {
                        "id": restaurant["id"],
                        "name": restaurant["name"],
                        "cuisine": restaurant["cuisine"],
                        "rating": restaurant["rating"],
                        "matching_dishes": [
                            compact_dish(dish)
                            for dish in restaurant["matching_dishes"]
                        ],
                    }
                    for restaurant in data["restaurants"]
                ],
                "total_dishes": data["total_dishes"],
                "applied_max_total": data["applied_max_total"],
            },
        }

    if name == "get_menu":

        return {
            "ok": True,
            "data": {
                "restaurant": {
                    "id": data["restaurant"]["id"],
                    "name": data["restaurant"]["name"],
                },
                "dishes": [
                    {
                        **compact_dish(dish),
                        **(
                            {"violations": dish["violations"]}
                            if dish["violations"]
                            else {}
                        ),
                    }
                    for dish in data["dishes"]
                ],
            },
        }

    return result
