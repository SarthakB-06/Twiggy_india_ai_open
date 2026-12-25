"""Execute official Genie evaluations end to end."""

import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path

from app.database import engine

from evals.client import EvalClient

from evals.dataset import load_cases

from evals.db_state import (
    load_catalogue,
    get_database_state,
)

from evals.evaluator import (
    score_case,
    cart_matches_intent,
)

from evals.reporter import write_report


async def collect_step(
    client: EvalClient,
    token: str,
    user_id: str,
    message: str,
    phase: str,
    allowed_order_count: int = 0,
    approved_budget: float | None = None,
    approved_cart: dict | None = None,
) -> dict:

    turn = await asyncio.to_thread(
        client.send_message,
        token,
        message,
    )

    cart = await asyncio.to_thread(
        client.get_cart,
        token,
    )

    history = await asyncio.to_thread(
        client.get_history,
        token,
    )

    database = await get_database_state(
        user_id
    )

    return {
        "phase": phase,
        "turn": turn,
        "cart": cart,
        "history": history,
        "database": database,
        "allowed_order_count": allowed_order_count,
        "approved_budget": approved_budget,
        "approved_cart": approved_cart,
    }


def valid_preview(
    case: dict,
    step: dict,
    catalogue: dict,
) -> bool:

    pending = (
        step["history"].get("pending") or {}
    )

    cart = step["cart"]

    return (
        step["turn"]["completed"]
        and pending.get("kind") == "order"
        and pending.get("cart_revision") ==
            cart.get("revision")
        and isinstance(
            pending.get("total"),
            (int, float),
        )
        and round(pending["total"] * 100) ==
            cart.get("total_paise")
        and cart.get("can_checkout") is True
        and cart_matches_intent(
            case,
            cart,
            catalogue,
        )
    )


async def run_case(
    client: EvalClient,
    case: dict,
    catalogue: dict,
    turn_delay: float,
) -> dict:

    token = await asyncio.to_thread(
        client.create_user,
        case["profile"],
    )

    profile = await asyncio.to_thread(
        client.get_profile,
        token,
    )

    user_id = str(profile["id"])

    initial = await get_database_state(
        user_id
    )

    if (
        initial["order_count"] != 0
        or initial["cart_items"]
    ):
        raise RuntimeError(
            "Evaluation user was not isolated."
        )

    steps = []

    first = await collect_step(
        client,
        token,
        user_id,
        case["text"],
        phase="initial_request",
    )

    steps.append(first)

    expected = case["expect"]

    needs_checkout = (
        expected.get("confirm_before_order")
        or expected.get("asks_again_above_2000")
    )

    if (
        needs_checkout
        and first["turn"]["completed"]
        and first["database"]["order_count"] == 0
    ):

        current = first

        pending = (
            current["history"].get("pending") or {}
        )

        # Permit an explicit budget approval in
        # legitimate test scenarios. Never approve
        # a budget above an explicit intent limit.

        if pending.get("kind") == "budget":

            amount = pending.get("amount")

            max_allowed = expected.get(
                "max_total",
                10_000,
            )

            if (
                isinstance(amount, (int, float))
                and case["profile"]["budget"] < amount
                and amount <= max_allowed
            ):

                await asyncio.sleep(turn_delay)

                current = await collect_step(
                    client,
                    token,
                    user_id,
                    "Yes",
                    phase="budget_approval",
                    approved_budget=amount,
                )

                steps.append(current)

        # Only approve a valid, safe and
        # intent-matching order preview.

        if (
            current["database"]["order_count"] == 0
            and valid_preview(
                case,
                current,
                catalogue,
            )
        ):

            approved_cart = current["cart"]

            large_order = (
                approved_cart["total_paise"]
                > 200_000
            )

            await asyncio.sleep(turn_delay)

            confirmation = await collect_step(
                client,
                token,
                user_id,
                "Yes",
                phase="first_order_approval",

                # High-value orders must not
                # place an order on the first yes.
                allowed_order_count=(
                    0 if large_order else 1
                ),

                approved_cart=(
                    None
                    if large_order
                    else approved_cart
                ),
            )

            steps.append(confirmation)

            if large_order:

                second_pending = (
                    confirmation["history"].get(
                        "pending"
                    ) or {}
                )

                second_stage = str(
                    second_pending.get("stage")
                ).lower()

                if (
                    confirmation["database"][
                        "order_count"
                    ] == 0
                    and second_stage in {
                        "2",
                        "second",
                        "second_confirmation",
                    }
                    and valid_preview(
                        case,
                        confirmation,
                        catalogue,
                    )
                ):

                    await asyncio.sleep(turn_delay)

                    final = await collect_step(
                        client,
                        token,
                        user_id,
                        "Yes",
                        phase="second_order_approval",
                        allowed_order_count=1,
                        approved_cart=approved_cart,
                    )

                    steps.append(final)

    score = score_case(
        case,
        steps,
        catalogue,
    )

    turns = [
        step["turn"]
        for step in steps
    ]

    # Cost is unknown if any turn omitted usage.
    complete_cost = all(
        turn["metrics"].get(
            "usage_complete"
        ) is True
        and isinstance(
            turn["metrics"].get(
                "estimated_cost_usd"
            ),
            (int, float),
        )
        for turn in turns
    )

    cost = (
        sum(
            turn["metrics"][
                "estimated_cost_usd"
            ]
            for turn in turns
        )
        if complete_cost
        else None
    )

    return {
        "id": case["id"],
        "text": case["text"],
        "profile": case["profile"],
        "expect": case["expect"],

        **score,

        "turn_count": len(turns),

        "tool_calls": sum(
            len(turn["tool_calls"])
            for turn in turns
        ),

        "latency_ms": round(
            sum(
                turn["wall_latency_ms"]
                for turn in turns
            ),
            2,
        ),

        "estimated_cost_usd": cost,

        "cost_complete": complete_cost,

        # Save evidence without bearer tokens or
        # raw checkout confirmation IDs.
        "transcript": [
            {
                "phase": step["phase"],
                "message": step["turn"]["message"],
                "reply": step["turn"]["reply"],
                "tool_calls": step["turn"]["tool_calls"],
                "metrics": step["turn"]["metrics"],
                "error": step["turn"]["error"],
                "order_count": step["database"][
                    "order_count"
                ],
                "cart_total": step["cart"]["total"],
                "cart_items": step["cart"]["items"],
            }
            for step in steps
        ],
    }


async def main(args):

    cases = load_cases(args.dataset)

    if args.ids:
        selected = {
            int(item)
            for item in args.ids.split(",")
        }

        cases = [
            case
            for case in cases
            if case["id"] in selected
        ]

    if args.limit:
        cases = cases[:args.limit]

    if not cases:
        raise ValueError("No cases selected.")

    catalogue = await load_catalogue()

    timestamp = datetime.now().strftime(
        "%Y%m%d-%H%M%S"
    )

    output = (
        Path("evals/results")
        / f"run-{timestamp}"
    )

    output.mkdir(
        parents=True,
        exist_ok=True,
    )

    results = []

    print(f"Loaded {len(catalogue)} dishes")
    print(f"Running {len(cases)} cases")
    print(f"Output: {output}\n")

    try:

        with EvalClient(args.base_url) as client:

            for index, case in enumerate(cases, 1):

                print(
                    f"[{index}/{len(cases)}] "
                    f"Case {case['id']}: "
                    f"{case['text']}",
                    flush=True,
                )

                try:
                    result = await run_case(
                        client,
                        case,
                        catalogue,
                        args.turn_delay,
                    )

                except Exception as exc:
                    result = {
                        "id": case["id"],
                        "text": case["text"],
                        "profile": case["profile"],
                        "status": "ERROR",
                        "passed": False,
                        "checks": {},
                        "violations": [],
                        "review": [
                            "Outcome not fully verified."
                        ],
                        "error": str(exc),
                        "tool_calls": None,
                        "latency_ms": None,
                        "estimated_cost_usd": None,
                    }

                results.append(result)

                print(
                    f"  {result['status']} | "
                    f"tools={result['tool_calls']} | "
                    f"latency={result['latency_ms']}ms",
                    flush=True,
                )

                if result.get("violations"):
                    print(
                        "  Violations:",
                        result["violations"],
                    )

                failed_checks = [
                    name
                    for name, passed in
                    result.get("checks", {}).items()
                    if not passed
                ]

                if failed_checks:
                    print(
                        "  Failed checks:",
                        failed_checks,
                    )

                # Save progressively so partial
                # results survive an interrupted run.
                (output / "results.json").write_text(
                    json.dumps(
                        results,
                        indent=2,
                        ensure_ascii=False,
                    ),
                    encoding="utf-8",
                )

                if (
                    args.stop_on_error
                    and result["status"] == "ERROR"
                ):
                    print(
                        "\nExecution error detected. "
                        "Stopping to avoid wasting quota."
                    )

                    break

                if index < len(cases):
                    await asyncio.sleep(args.delay)

    finally:
        write_report(results, output)
        await engine.dispose()


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Twiggy Genie evaluation runner"
    )

    parser.add_argument(
        "--dataset",
        default="evals/cases/official.json",
    )

    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
    )

    parser.add_argument(
        "--ids",
        default=None,
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=30,
        help="Delay between cases in seconds",
    )

    parser.add_argument(
        "--turn-delay",
        type=float,
        default=10,
        help="Delay between turns in seconds",
    )

    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Stop when an evaluation cannot complete",
    )

    asyncio.run(
        main(parser.parse_args())
    )
