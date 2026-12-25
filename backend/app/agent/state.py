"""Agent state definitions."""
from typing import TypedDict, NotRequired

from langgraph.graph import MessagesState


import re



AFFIRMATIVE_MESSAGES = {
    "yes",
    "yes please",
    "yes confirm",
    "confirm",
    "confirm order",
    "place the order",
    "yes place the order",
    "go ahead",
    "haan",
    "han",
    "ha",
    "haan kar do",
    "kar do",
    "order kar do",
}

def is_explicit_approval(message: str) -> bool:

    normalized = re.sub(
        r"[^\w\s]",
        "",
        message.casefold(),
    )

    normalized = " ".join(normalized.split())

    return normalized in AFFIRMATIVE_MESSAGES

class GenieState(MessagesState):
    steps: int

    reply: str

    stop: bool

class TurnMetrics(TypedDict):
    tool_calls: int
    input_tokens: int
    output_tokens: int
    usage_complete: bool

    estimated_cost_usd: NotRequired[float]

    estimated_aicredits_cost_inr: NotRequired[float]

    provider_usage: NotRequired[dict]

    provider_failures: NotRequired[int]