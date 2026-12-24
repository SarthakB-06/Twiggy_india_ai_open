import {
  apiRequest,
  API_BASE_URL,
  ApiError,
} from "./api";

import { readSSE } from "./sse";

import type {
  CartResponse,
  CartMutation,
  OrderResponse,
} from "../types/commerce";

export const commerceApi = {
  getCart(
    token: string,
    signal?: AbortSignal,
  ) {
    return apiRequest<CartResponse>("/api/cart", {
      token,
      signal,
    });
  },

  mutateCart(
    token: string,
    mutation: CartMutation,
  ) {
    return apiRequest<CartResponse>("/api/cart/items", {
      token,
      method: "POST",
      body: JSON.stringify(mutation),
    });
  },

  getOrder(
    token: string,
    orderId: string,
    signal?: AbortSignal,
  ) {
    return apiRequest<OrderResponse>(
      `/api/orders/${encodeURIComponent(orderId)}`,
      {
        token,
        signal,
      },
    );
  },

  async *streamOrder(
    token: string,
    orderId: string,
    signal?: AbortSignal,
  ): AsyncGenerator<OrderResponse> {
    const response = await fetch(
      `${API_BASE_URL}/api/orders/${encodeURIComponent(orderId)}/events`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "text/event-stream",
        },
        signal,
      },
    );

    if (!response.ok) {
      throw new ApiError(
        response.status,
        `Order tracking connection failed (${response.status}).`,
      );
    }

    if (
      !response.body ||
      !response.headers
        .get("content-type")
        ?.includes("text/event-stream")
    ) {
      throw new Error("Invalid order tracking stream.");
    }

    for await (const event of readSSE(response.body)) {
      if (event.event === "order_status") {
        yield event.data as unknown as OrderResponse;
      }

      if (event.event === "error") {
        throw new Error(
          String(event.data.message || "Tracking failed."),
        );
      }

      if (event.event === "done") {
        break;
      }
    }
  },
};