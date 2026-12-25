"""LLM provider configuration and fault-tolerant inference."""

import logging
from typing import Any

from groq import (
    APIConnectionError as GroqConnectionError,
    APIStatusError as GroqStatusError,
)

from openai import (
    APIConnectionError as OpenAIConnectionError,
    APIStatusError as OpenAIStatusError,
)

from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI

from app.config import settings


logger = logging.getLogger(__name__)


def create_model(provider: str):

    common = {
        "model": settings.genie_model,
        "temperature": 0,
        "max_tokens": 1000,
        "timeout": 30,
        "max_retries": 0,
    }

    if provider == "aicredits":

        if not settings.aicredits_api_key:
            raise RuntimeError(
                "AICredits API key is not configured"
            )

        return ChatOpenAI(
            **common,
            base_url=settings.aicredits_base_url,
            api_key=(
                settings.aicredits_api_key
                .get_secret_value()
            ),
        )

    if provider == "groq":

        return ChatGroq(
            **common,
            api_key=settings.groq_api_key,
        )

    raise ValueError(
        f"Unsupported LLM provider: {provider}"
    )


def create_bound_models(
    tools: list[dict],
) -> dict[str, Any]:

    primary = settings.genie_llm_provider

    providers = [primary]

    if settings.genie_enable_fallback:

        secondary = (
            "groq"
            if primary == "aicredits"
            else "aicredits"
        )

        if (
            secondary != "aicredits"
            or settings.aicredits_api_key
        ):
            providers.append(secondary)

    return {
        provider: create_model(provider).bind_tools(tools)
        for provider in providers
    }


def is_retryable_error(error: Exception) -> bool:

    if isinstance(
        error,
        (GroqConnectionError, OpenAIConnectionError),
    ):
        return True

    if isinstance(
        error,
        (GroqStatusError, OpenAIStatusError),
    ):
        status = error.status_code

        return (
            status in {402, 408, 429}
            or 500 <= status < 600
        )

    return False


async def invoke_with_fallback(
    models: dict[str, Any],
    messages,
    context,
):

    preferred = context.preferred_provider

    providers = [preferred] + [
        provider
        for provider in models
        if provider != preferred
    ]

    for index, provider in enumerate(providers):

        try:

            response = await models[provider].ainvoke(
                messages
            )

            # If fallback succeeded, continue using that
            # provider for the remainder of this turn.
            context.preferred_provider = provider

            return response, provider

        except Exception as error:

            if not is_retryable_error(error):
                raise

            context.metrics["provider_failures"] = (
                context.metrics.get(
                    "provider_failures", 0
                ) + 1
            )

            # Failed requests may not expose token usage.
            context.metrics["usage_complete"] = False

            logger.warning(
                "LLM provider %s failed (%s)",
                provider,
                type(error).__name__,
            )

            if index == len(providers) - 1:
                raise

            next_provider = providers[index + 1]

            context.emit(
                "status",
                {
                    "message": (
                        "Inference provider temporarily "
                        "unavailable. Switching provider..."
                    )
                },
            )

            logger.info(
                "Switching LLM provider from %s to %s",
                provider,
                next_provider,
            )