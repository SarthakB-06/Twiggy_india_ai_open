import {
  useEffect,
  useState,
} from "react";

import {
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { commerceApi } from "../lib/commerceApi";
import { ApiError } from "../lib/api";
import { useAuthStore } from "../stores/authStore";

import type {
  OrderStatus,
} from "../types/commerce";

function isTerminal(status?: OrderStatus) {
  return (
    status === "DELIVERED" ||
    status === "CANCELLED"
  );
}

export function useOrderTracking(
  token: string,
  userId: string,
  orderId: string,
) {
  const queryClient = useQueryClient();
  const logout = useAuthStore((state) => state.logout);

  const [pushConnected, setPushConnected] =
    useState(false);

  const query = useQuery({
    queryKey: ["order", userId, orderId],

    queryFn: ({ signal }) =>
      commerceApi.getOrder(
        token,
        orderId,
        signal,
      ),

    staleTime: 0,

    retry: false,

    // Poll only when the SSE connection is unavailable.
    refetchInterval: (query) => {
      const error = query.state.error;

      if (
        error instanceof ApiError &&
        [401, 403, 404].includes(error.status)
      ) {
        return false;
      }

      return (
        pushConnected ||
        isTerminal(query.state.data?.status)
      )
        ? false
        : 2500;
    },
  });

  useEffect(() => {
    if (
      query.error instanceof ApiError &&
      query.error.status === 401
    ) {
      logout();
    }
  }, [query.error, logout]);

  useEffect(() => {
    const controller = new AbortController();

    async function subscribe() {
      try {
        for await (
          const order of commerceApi.streamOrder(
            token,
            orderId,
            controller.signal,
          )
        ) {
          if (controller.signal.aborted) return;

          // Avoid a previous REST request overwriting
          // the newly received SSE snapshot.
          await queryClient.cancelQueries({
            queryKey: ["order", userId, orderId],
          });

          if (controller.signal.aborted) return;

          queryClient.setQueryData(
            ["order", userId, orderId],
            order,
          );

          setPushConnected(true);

          if (isTerminal(order.status)) {
            break;
          }
        }
      } catch (error) {
        if (controller.signal.aborted) return;

        if (
          error instanceof ApiError &&
          error.status === 401
        ) {
          logout();
        }

        // Normal REST polling remains available
        // if the SSE connection fails.
      } finally {
        if (!controller.signal.aborted) {
          setPushConnected(false);
        }
      }
    }

    void subscribe();

    return () => {
      controller.abort();
    };
  }, [
    token,
    userId,
    orderId,
    queryClient,
    logout,
  ]);

  return {
    order: query.data,
    loading: query.isPending,
    error: query.error?.message || "",
    pushConnected,
    terminal: isTerminal(query.data?.status),
  };
}