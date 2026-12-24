import {
  useEffect,
  useRef,
} from "react";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { commerceApi } from "../lib/commerceApi";
import { ApiError } from "../lib/api";
import { useAuthStore } from "../stores/authStore";

import type {
  CartMutation,
} from "../types/commerce";

interface Options {
  token: string;
  userId: string;
  cartEvent: unknown;
  agentBusy: boolean;
}

export function useCart({
  token,
  userId,
  cartEvent,
  agentBusy,
}: Options) {
  const queryClient = useQueryClient();
  const logout = useAuthStore((state) => state.logout);

  const mutationLock = useRef(false);

  const queryKey = ["cart", userId];

  const cartQuery = useQuery({
    queryKey,

    queryFn: ({ signal }) =>
      commerceApi.getCart(token, signal),

    staleTime: 0,

    refetchOnWindowFocus: true,

    retry: (failureCount, error) =>
      !(error instanceof ApiError && error.status === 401) &&
      failureCount < 1,
  });

  // Refresh when the agent emits a commerce event
  // or finishes processing a turn.
  useEffect(() => {
    void queryClient.invalidateQueries({
      queryKey: ["cart", userId],
    });
  }, [
    cartEvent,
    agentBusy,
    queryClient,
    userId,
  ]);

  useEffect(() => {
    const error = cartQuery.error;

    if (
      error instanceof ApiError &&
      error.status === 401
    ) {
      logout();
    }
  }, [cartQuery.error, logout]);

  const mutation = useMutation({
    mutationFn: (input: CartMutation) =>
      commerceApi.mutateCart(token, input),

    // Do not automatically repeat commerce mutations.
    retry: false,

    onMutate: async () => {
      await queryClient.cancelQueries({
        queryKey: ["cart", userId],
      });
    },

    onSuccess: (cart) => {
      queryClient.setQueryData(
        ["cart", userId],
        cart,
      );
    },

    onError: (error) => {
      if (
        error instanceof ApiError &&
        error.status === 401
      ) {
        logout();
      }
    },

    onSettled: async () => {
      await queryClient.invalidateQueries({
        queryKey: ["cart", userId],
      });
    },
  });

  async function mutate(input: CartMutation) {
    if (agentBusy || mutationLock.current) {
      return;
    }

    mutationLock.current = true;

    try {
      await mutation.mutateAsync(input);
    } catch {
      // Error is exposed through mutation.error.
    } finally {
      mutationLock.current = false;
    }
  }

  return {
    cart: cartQuery.data,

    loading: cartQuery.isPending,
    fetching: cartQuery.isFetching,
    updating: mutation.isPending,

    error:
      mutation.error?.message ||
      cartQuery.error?.message ||
      "",

    mutate,

    refresh: () => cartQuery.refetch(),
  };
}