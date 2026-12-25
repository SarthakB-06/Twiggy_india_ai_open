import unittest

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx

from openai import APIConnectionError

from app.agent.providers import invoke_with_fallback


class ProviderFallbackTests(
    unittest.IsolatedAsyncioTestCase
):

    def make_context(self):

        return SimpleNamespace(
            preferred_provider="aicredits",
            metrics={
                "provider_failures": 0,
                "usage_complete": True,
            },
            emit=Mock(),
        )

    def connection_error(self):

        return APIConnectionError(
            request=httpx.Request(
                "POST",
                "https://example.invalid",
            )
        )

    async def test_primary_success(self):

        primary = AsyncMock()
        fallback = AsyncMock()

        primary.ainvoke.return_value = "Primary reply"

        response, provider = await invoke_with_fallback(
            {
                "aicredits": primary,
                "groq": fallback,
            },
            ["messages"],
            self.make_context(),
        )

        self.assertEqual(response, "Primary reply")
        self.assertEqual(provider, "aicredits")

        fallback.ainvoke.assert_not_awaited()

    async def test_fallback_success(self):

        primary = AsyncMock()
        fallback = AsyncMock()

        primary.ainvoke.side_effect = (
            self.connection_error()
        )

        fallback.ainvoke.return_value = "Fallback reply"

        context = self.make_context()

        response, provider = await invoke_with_fallback(
            {
                "aicredits": primary,
                "groq": fallback,
            },
            ["messages"],
            context,
        )

        self.assertEqual(response, "Fallback reply")
        self.assertEqual(provider, "groq")
        self.assertEqual(context.preferred_provider, "groq")

        self.assertEqual(
            context.metrics["provider_failures"],
            1,
        )

        primary.ainvoke.assert_awaited_once()
        fallback.ainvoke.assert_awaited_once()

    async def test_both_providers_fail(self):

        primary = AsyncMock()
        fallback = AsyncMock()

        primary.ainvoke.side_effect = (
            self.connection_error()
        )

        fallback.ainvoke.side_effect = (
            self.connection_error()
        )

        with self.assertRaises(APIConnectionError):

            await invoke_with_fallback(
                {
                    "aicredits": primary,
                    "groq": fallback,
                },
                ["messages"],
                self.make_context(),
            )

        primary.ainvoke.assert_awaited_once()
        fallback.ainvoke.assert_awaited_once()

    async def test_nonretryable_error(self):

        primary = AsyncMock()
        fallback = AsyncMock()

        primary.ainvoke.side_effect = ValueError(
            "Invalid schema"
        )

        with self.assertRaises(ValueError):

            await invoke_with_fallback(
                {
                    "aicredits": primary,
                    "groq": fallback,
                },
                ["messages"],
                self.make_context(),
            )

        fallback.ainvoke.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()