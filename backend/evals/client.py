"""HTTP and SSE client for end-to-end Genie evaluations."""

import json
import time
from typing import Any

import httpx


class EvalClient:

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
    ):
        self.client = httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=httpx.Timeout(
                120.0,
                connect=10.0,
            ),
        )

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.client.close()

    @staticmethod
    def headers(token: str) -> dict:
        return {
            "Authorization": f"Bearer {token}",
        }

    def create_user(self, profile: dict) -> str:
        response = self.client.post(
            "/api/eval/token",
            json=profile,
        )

        response.raise_for_status()

        return response.json()["token"]

    def get_profile(self, token: str) -> dict:
        response = self.client.get(
            "/api/profile/me",
            headers=self.headers(token),
        )

        response.raise_for_status()

        return response.json()

    def get_cart(self, token: str) -> dict:
        response = self.client.get(
            "/api/cart",
            headers=self.headers(token),
        )

        response.raise_for_status()

        return response.json()

    def get_history(self, token: str) -> dict:
        response = self.client.get(
            "/api/chat/history",
            headers=self.headers(token),
        )

        response.raise_for_status()

        return response.json()

    def get_order(
        self,
        token: str,
        order_id: str,
    ) -> dict:
        response = self.client.get(
            f"/api/orders/{order_id}",
            headers=self.headers(token),
        )

        response.raise_for_status()

        return response.json()

    def send_message(
        self,
        token: str,
        message: str,
    ) -> dict[str, Any]:

        start = time.perf_counter()

        result: dict[str, Any] = {
            "message": message,
            "reply": "",
            "events": [],
            "tool_calls": [],
            "metrics": {},
            "pending": False,
            "last_order_id": None,
            "completed": False,
            "error": None,
        }

        event_name = "message"
        data_lines: list[str] = []

        try:
            with self.client.stream(
                "POST",
                "/api/chat",
                headers={
                    **self.headers(token),
                    "Accept": "text/event-stream",
                },
                json={"message": message},
            ) as response:

                response.raise_for_status()

                if "text/event-stream" not in response.headers.get(
                    "content-type", ""
                ):
                    raise RuntimeError(
                        "Expected an SSE response."
                    )

                for line in response.iter_lines():

                    if line.startswith(":"):
                        continue

                    if line.startswith("event:"):
                        event_name = line[6:].strip()
                        continue

                    if line.startswith("data:"):
                        data_lines.append(
                            line[5:].lstrip(" ")
                        )
                        continue

                    if line != "":
                        continue

                    if not data_lines:
                        event_name = "message"
                        continue

                    data = json.loads(
                        "\n".join(data_lines)
                    )

                    result["events"].append({
                        "event": event_name,
                        "data": data,
                    })

                    if event_name == "delta":
                        result["reply"] += data.get(
                            "text", ""
                        )

                    elif event_name == "tool_start":
                        result["tool_calls"].append(
                            data.get("name")
                        )

                    elif event_name == "done":
                        result["reply"] = data.get(
                            "reply",
                            result["reply"],
                        )

                        result["pending"] = data.get(
                            "pending", False
                        )

                        result["last_order_id"] = data.get(
                            "last_order_id"
                        )

                        result["metrics"] = data.get(
                            "metrics", {}
                        )

                        result["completed"] = True

                        break

                    elif event_name == "error":
                        result["error"] = data.get(
                            "message",
                            "Agent execution failed.",
                        )
                        break

                    event_name = "message"
                    data_lines = []

            if (
                not result["completed"]
                and not result["error"]
            ):
                result["error"] = (
                    "Stream ended without a done event."
                )

        except Exception as exc:
            result["error"] = str(exc)

        finally:
            result["wall_latency_ms"] = round(
                (time.perf_counter() - start) * 1000,
                2,
            )

        return result