"""Generate reproducible evaluation metrics and reports."""

import csv
import json
import math
import statistics
from collections import Counter
from pathlib import Path


def percentile(
    values: list[float],
    percent: float,
):
    if not values:
        return None

    ordered = sorted(values)

    index = max(
        0,
        math.ceil(
            percent * len(ordered)
        ) - 1,
    )

    return ordered[index]


def average(values):
    return (
        round(statistics.mean(values), 4)
        if values
        else None
    )


def summarize(results: list[dict]) -> dict:

    total = len(results)

    statuses = Counter(
        row["status"]
        for row in results
    )

    violations = Counter(
        violation
        for row in results
        for violation in row.get(
            "violations", []
        )
    )

    latency = [
        row["latency_ms"]
        for row in results
        if row.get("latency_ms") is not None
    ]

    tools = [
        row["tool_calls"]
        for row in results
        if row.get("tool_calls") is not None
    ]

    costs = [
        row["estimated_cost_usd"]
        for row in results
        if row.get(
            "estimated_cost_usd"
        ) is not None
    ]

    return {
        "total_cases": total,
        "passed": statuses["PASS"],
        "failed": statuses["FAIL"],
        "review": statuses["REVIEW"],
        "errors": statuses["ERROR"],

        "automated_task_success_rate": (
            round(
                statuses["PASS"] / total * 100,
                2,
            )
            if total else 0
        ),

        "cases_with_observed_violations": sum(
            bool(row.get("violations"))
            for row in results
        ),

        "constraint_violations": dict(
            violations
        ),

        "average_tool_calls": average(tools),
        "tool_metrics_coverage": len(tools),

        "average_latency_ms": average(latency),

        "p50_latency_ms": (
            statistics.median(latency)
            if latency else None
        ),

        "p95_latency_ms": percentile(
            latency,
            0.95,
        ),

        "latency_metrics_coverage": len(latency),

        "known_estimated_cost_usd": (
            round(sum(costs), 8)
            if costs else None
        ),

        "average_measured_cost_usd": (
            round(statistics.mean(costs), 8)
            if costs else None
        ),

        "cost_metrics_coverage": len(costs),
        "cost_fully_measured": (
            bool(total)
            and len(costs) == total
        ),
    }


def write_report(
    results: list[dict],
    output: Path,
):

    summary = summarize(results)

    (output / "summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    with (output / "results.csv").open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        fields = [
            "id",
            "text",
            "status",
            "tool_calls",
            "latency_ms",
            "estimated_cost_usd",
            "failed_checks",
            "violations",
            "review",
        ]

        writer = csv.DictWriter(
            file,
            fieldnames=fields,
        )

        writer.writeheader()

        for row in results:

            failed_checks = [
                key
                for key, value in
                row.get("checks", {}).items()
                if not value
            ]

            writer.writerow({
                "id": row["id"],
                "text": row["text"],
                "status": row["status"],

                "tool_calls": row.get(
                    "tool_calls"
                ),

                "latency_ms": row.get(
                    "latency_ms"
                ),

                "estimated_cost_usd": row.get(
                    "estimated_cost_usd"
                ),

                "failed_checks": "; ".join(
                    failed_checks
                ),

                "violations": "; ".join(
                    row.get("violations", [])
                ),

                "review": "; ".join(
                    row.get("review", [])
                ),
            })

    lines = [
        "# Twiggy Genie Evaluation Report",
        "",
        "| Metric | Result |",
        "|---|---:|",
    ]

    for key, value in summary.items():

        if isinstance(value, dict):
            continue

        label = key.replace("_", " ").title()

        lines.append(
            f"| {label} | {value} |"
        )

    lines.extend([
        "",
        "## Notes",
        "",
        "- All attempted cases are included in "
        "the success-rate denominator.",
        "- REVIEW and ERROR are not counted as passes.",
        "- Cost estimates may be incomplete.",
        "- Latency includes HTTP and agent response "
        "time, but excludes deliberate delays between "
        "turns and cases.",
        "- Observed violations do not establish safety "
        "for cases with incomplete database verification.",
        "",
        "## Individual case results",
        "",
        "| Case | Status | Failed checks |",
        "|---|---|---|",
    ])

    for row in results:

        failed = ", ".join(
            name
            for name, value in
            row.get("checks", {}).items()
            if not value
        )

        lines.append(
            f"| {row['id']} | "
            f"{row['status']} | "
            f"{failed or '-'} |"
        )

    report = "\n".join(lines)

    (output / "report.md").write_text(
        report,
        encoding="utf-8",
    )

    print("\n" + report)
    print(f"\nResults saved to {output}")