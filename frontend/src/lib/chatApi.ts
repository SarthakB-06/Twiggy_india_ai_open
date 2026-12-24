import {
  API_BASE_URL,
  ApiError,
  apiRequest,
} from "./api";

import { readSSE } from "./sse";

import type {
  ChatHistory,
  ServerEvent,
} from "../types/chat";

export const chatApi = {
  history: (
    token: string,
    signal?: AbortSignal,
  ) =>
    apiRequest<ChatHistory>("/api/chat/history", {
      token,
      signal,
    }),

  async *stream(
    token: string,
    message: string,
    signal?: AbortSignal,
  ): AsyncGenerator<ServerEvent> {
    const response = await fetch(
      `${API_BASE_URL}/api/chat`,
      {
        method: "POST",

        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
          Authorization: `Bearer ${token}`,
        },

        body: JSON.stringify({ message }),
        signal,
      },
    );

    if (!response.ok) {
      const data = await response
        .json()
        .catch(() => null);

      const detail =
        typeof data?.detail === "string"
          ? data.detail
          : `Request failed (${response.status}).`;

      throw new ApiError(response.status, detail);
    }

    if (!response.body) {
      throw new Error(
        "Genie did not return a response stream.",
      );
    }

    const contentType =
      response.headers.get("content-type") || "";

    if (!contentType.includes("text/event-stream")) {
      throw new Error(
        "Genie returned an unexpected response format.",
      );
    }

    let completed = false;

    for await (const event of readSSE(response.body)) {
      if (event.event === "error") {
        throw new Error(
          typeof event.data.message === "string"
            ? event.data.message
            : "Genie encountered an error.",
        );
      }

      if (event.event === "done") {
        completed = true;
      }

      yield event;

      if (completed) break;
    }

    if (!completed) {
      throw new Error(
        "The connection ended before Genie completed its response.",
      );
    }
  },
};