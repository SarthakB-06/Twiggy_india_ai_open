import json
import time
import uuid
from typing import Callable

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
)
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.config import settings
from app.database import AsyncSessionLocal
from app.models import Conversation
from app.agent.graph import (
    TurnContext,
    build_graph,
    traced_tool_call,
)
from app.agent.mcp_client import (
    connect_mcp,
    discover_tools,
)
from app.agent.prompts import SYSTEM_PROMPT
from app.agent.state import is_explicit_approval
from app.agent.safety import direct_food_conflict


from app.agent.meal_router import try_meal_route

async def get_conversation(
    db,
    user_id: uuid.UUID,
) -> Conversation:

    statement = (
        insert(Conversation)
        .values(
            user_id=user_id,
            history=[],
            recent_dishes=[],
            pending=None,
        )
        .on_conflict_do_nothing(
            index_elements=["user_id"]
        )
    )

    await db.execute(statement)

    # Commit creation before invoking remote commerce tools.
    await db.commit()

    statement = (
        select(Conversation)
        .where(Conversation.user_id == user_id)
        .with_for_update()
    )

    return await db.scalar(statement)


async def handle_order_approval(
    conversation: Conversation,
    context: TurnContext,
) -> str:

    pending = conversation.pending

    result = await traced_tool_call(
        context,
        "place_order",
        {
            "confirmation_id":
                pending["confirmation_id"],
        },
    )

    if not result["ok"]:

        conversation.pending = None

        return (
            "I couldn't complete that confirmation. "
            "Your cart or preview may have changed. "
            "Please request a fresh order preview."
        )

    data = result["data"]

    if data["status"] == "SECOND_CONFIRMATION_REQUIRED":

        conversation.pending = {
            "kind": "order",
            "stage": 2,
            "confirmation_id":
                data["confirmation_id"],
            "total": data["total"],
        }

        return (
            f"Your order totals ₹{data['total']:.2f}. "
            "Because it exceeds ₹2,000, I need your "
            "confirmation once more. Reply yes to confirm."
        )

    conversation.pending = None

    conversation.last_order_id = data["order_id"]
    context.recent_dishes = []

    order = data["order"]

    cart = await traced_tool_call(
        context,
        "view_cart",
        {},
    )

    return (
        "Your order has been placed successfully!\n\n"
        f"Restaurant: {order['restaurant_name']}\n"
        f"Total: ₹{order['total']:.2f}\n"
        f"Estimated delivery: {order['eta_minutes']} minutes\n"
        f"Status: {order['status']}\n"
        f"Order ID: {order['order_id']}\n\n"
        "You can track your order here in Genie."
    )


def build_messages(
    conversation: Conversation,
    user_message: str,
    profile: dict,
    current_cart: dict,
    additional_context: str = "",
):

    context_data = {
        "profile": profile,
        "current_cart": current_cart,
        "recent_dishes": conversation.recent_dishes,
        "last_order_id": conversation.last_order_id,
    }

    messages = [
        SystemMessage(
            content=(
                SYSTEM_PROMPT
                + "\nCurrent server-provided context:\n"
                + json.dumps(
                    context_data,
                    ensure_ascii=False,
                )
                + "\n"
                + additional_context
            )
        )
    ]

    for entry in conversation.history[-6:]:

        if entry["role"] == "user":
            messages.append(
                HumanMessage(content=entry["content"])
            )

        elif entry["role"] == "assistant":
            messages.append(
                AIMessage(content=entry["content"])
            )

    messages.append(
        HumanMessage(content=user_message)
    )

    return messages


async def run_turn(
    user_id: uuid.UUID,
    token: str,
    profile: dict,
    user_message: str,
    emit: Callable[[str, dict], None],
) -> None:

    started = time.perf_counter()

    emit("status", {"message": "Understanding your request"})

    async with AsyncSessionLocal() as db:

        conversation = await get_conversation(
            db,
            user_id,
        )

        async with connect_mcp(token) as session:

            context = TurnContext(
                session=session,
                emit=emit,
                recent_dishes=conversation.recent_dishes,
                user_message=user_message,
                saved_allergens=list(profile.get("allergens", [])),
            )

            pending = conversation.pending

            reply = None
            additional_context = ""

            approved = (
                pending is not None
                and is_explicit_approval(user_message)
            )

            if approved and pending["kind"] == "order":

                reply = await handle_order_approval(
                    conversation,
                    context,
                )

            elif approved and pending["kind"] == "budget":

                result = await traced_tool_call(
                    context,
                    "add_to_cart",
                    {
                        "operation": "set_budget",
                        "max_total": pending["amount"],
                    },
                )

                conversation.pending = None

                if result["ok"]:

                    additional_context = (
                        f"The user explicitly approved a new "
                        f"budget of INR {pending['amount']}. "
                        "The budget has been updated successfully. "
                        "Continue the previously requested task "
                        "if applicable."
                    )

                else:

                    reply = (
                        "I couldn't update the cart budget. "
                        "Please review your current cart."
                    )

            elif pending is not None:

                # New instructions revoke pending approval.
                conversation.pending = None

            if reply is None and not approved:

                conflict = direct_food_conflict(
                    user_message,
                    profile,
                )

                if conflict:

                    conversation.pending = None

                    reply = (
                        f"{conflict} "
                        "Would you like me to find a suitable alternative?"
                    )

            if reply is None:

                cart_result = await traced_tool_call(
                    context,
                    "view_cart",
                    {},
                )

                if not cart_result["ok"]:
                    raise RuntimeError("Could not retrieve cart")

                # Deterministic fast path for simple initial
                # requests. Contextual and multi-turn requests
                # continue through the existing LangGraph agent.
                if (
                    not conversation.history
                    and pending is None
                    and not approved
                ):
                    reply = await try_meal_route(
                        context,
                        cart_result["data"],
                    )

                if reply is None:

                    tools = await discover_tools(session)

                    graph = build_graph(
                        context,
                        tools,
                    )

                    messages = build_messages(
                        conversation,
                        user_message,
                        profile,
                        cart_result["data"],
                        additional_context,
                    )

                    result = await graph.ainvoke(
                        {
                            "messages": messages,
                            "steps": 0,
                            "reply": "",
                            "stop": False,
                        },
                        config={
                            "recursion_limit":
                                settings.genie_max_steps * 3 + 10,
                        },
                    )

                    reply = result["reply"]

                conversation.pending = context.pending

            conversation.recent_dishes = (
                context.recent_dishes
            )

            conversation.history = (
                conversation.history
                + [
                    {
                        "role": "user",
                        "content": user_message,
                    },
                    {
                        "role": "assistant",
                        "content": reply,
                    },
                ]
            )[-40:]

            await db.commit()

            if not context.streamed_reply:

                emit(
                    "delta",
                    {"text": reply},
                )

            usage = context.metrics

            estimated_cost = round(
                usage.get("estimated_cost_usd", 0.0),
                8,
            )

            emit(
                "done",
                {
                    "reply": reply,
                    "pending": (
                        conversation.pending is not None
                    ),
                    "last_order_id":
                        conversation.last_order_id,
                    "metrics": {
                        **usage,
                        "estimated_cost_usd": estimated_cost,
                        "latency_ms": round(
                            (time.perf_counter() - started)
                            * 1000,
                            2,
                        ),
                    },
                },
            )
