import {
  ShoppingBag,
  Plus,
  Minus,
  Trash2,
  Clock3,
  ShieldCheck,
  CircleAlert,
  LoaderCircle,
  RefreshCw,
} from "lucide-react";

import type {
  CartResponse,
  CartMutation,
} from "../../types/commerce";

import { formatMoney } from "../../lib/money";

interface Props {
  cart?: CartResponse;

  loading: boolean;
  updating: boolean;
  disabled: boolean;

  error: string;

  onMutate: (input: CartMutation) => void;
  onPreview: () => void;
  onRefresh: () => void;
}

function violationText(violation: unknown): string {
  if (typeof violation === "string") {
    return violation;
  }

  if (
    violation &&
    typeof violation === "object" &&
    "message" in violation
  ) {
    return String(violation.message);
  }

  return "One or more checkout constraints are not satisfied.";
}

export default function CartPanel({
  cart,
  loading,
  updating,
  disabled,
  error,
  onMutate,
  onPreview,
  onRefresh,
}: Props) {
  const locked = disabled || updating || loading;

  const budget = cart?.budget ?? 0;
  const total = cart?.total ?? 0;

  const utilization =
    budget > 0
      ? Math.min(100, (total / budget) * 100)
      : 0;

  const remaining = budget - total;
  const overBudget = remaining < 0;

  return (
    <section className="panel overflow-hidden">
      <div className="flex items-center justify-between border-b border-line p-4">
        <div className="flex items-center gap-2">
          <ShoppingBag
            size={20}
            className="text-twiggy-600"
          />

          <h2 className="font-semibold">Your cart</h2>

          {!!cart?.item_count && (
            <span className="rounded-full bg-twiggy-100 px-2 py-0.5 text-xs font-medium text-twiggy-700">
              {cart.item_count}
            </span>
          )}
        </div>

        <button
          type="button"
          aria-label="Refresh cart"
          disabled={locked}
          onClick={onRefresh}
          className="rounded-lg p-2 text-muted hover:bg-twiggy-50"
        >
          <RefreshCw
            size={15}
            className={loading ? "animate-spin" : ""}
          />
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="m-4 flex items-start gap-2 rounded-xl bg-red-50 p-3 text-xs text-red-700"
        >
          <CircleAlert size={16} className="shrink-0" />
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-12">
          <LoaderCircle
            size={25}
            className="animate-spin text-twiggy-600"
          />
        </div>
      ) : !cart ? (
        <p className="p-5 text-sm text-muted">
          Cart unavailable.
        </p>
      ) : (
        <div className="p-4">
          {cart.items.length === 0 ? (
            <div className="py-8 text-center">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-twiggy-50 text-twiggy-600">
                <ShoppingBag size={26} />
              </div>

              <p className="mt-4 text-sm font-semibold">
                Your cart is empty
              </p>

              <p className="mt-2 text-xs leading-relaxed text-muted">
                Ask Genie to find something delicious.
              </p>
            </div>
          ) : (
            <>
              <p className="mb-4 text-xs font-medium text-muted">
                {cart.restaurant_name}
              </p>

              <div className="space-y-4">
                {cart.items.map((item) => (
                  <div
                    key={item.id}
                    className="border-b border-line pb-4 last:border-0"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="break-words text-sm font-semibold">
                          {item.name}
                        </p>

                        <p className="mt-1 text-xs text-muted">
                          {formatMoney(item.price)} each
                        </p>
                      </div>

                      <p className="shrink-0 text-sm font-semibold">
                        {formatMoney(item.line_total)}
                      </p>
                    </div>

                    <div className="mt-3 flex items-center justify-between">
                      <div className="flex items-center gap-2 rounded-lg border border-line p-1">
                        <button
                          type="button"
                          disabled={locked}
                          aria-label={`Decrease ${item.name} quantity`}
                          className="rounded-md p-1.5 hover:bg-twiggy-50"
                          onClick={() =>
                            onMutate(
                              item.quantity === 1
                                ? {
                                    operation: "remove",
                                    dish_id: item.id,
                                  }
                                : {
                                    operation: "set_quantity",
                                    dish_id: item.id,
                                    quantity: item.quantity - 1,
                                  },
                            )
                          }
                        >
                          <Minus size={15} />
                        </button>

                        <span className="min-w-5 text-center text-sm font-medium">
                          {item.quantity}
                        </span>

                        <button
                          type="button"
                          disabled={locked}
                          aria-label={`Increase ${item.name} quantity`}
                          className="rounded-md p-1.5 hover:bg-twiggy-50"
                          onClick={() =>
                            onMutate({
                              operation: "set_quantity",
                              dish_id: item.id,
                              quantity: item.quantity + 1,
                            })
                          }
                        >
                          <Plus size={15} />
                        </button>
                      </div>

                      <button
                        type="button"
                        disabled={locked}
                        aria-label={`Remove ${item.name}`}
                        className="rounded-lg p-2 text-muted hover:bg-red-50 hover:text-red-600"
                        onClick={() =>
                          onMutate({
                            operation: "remove",
                            dish_id: item.id,
                          })
                        }
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>

                    {item.eligible === false && (
                      <p className="mt-2 text-xs text-red-600">
                        This item conflicts with current constraints.
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </>
          )}

          <div className="mt-4 space-y-3 border-t border-line pt-4">
            <div className="flex items-center justify-between text-xs">
              <span className="text-muted">
                Active budget
              </span>

              <span className="font-medium">
                {formatMoney(budget)}
              </span>
            </div>

            <div className="h-2 overflow-hidden rounded-full bg-stone-200">
              <div
                className={`h-full rounded-full transition-[width] duration-300 ${
                  overBudget
                    ? "bg-red-500"
                    : "bg-safety"
                }`}
                style={{ width: `${utilization}%` }}
              />
            </div>

            <p
              className={`text-xs ${
                overBudget
                  ? "text-red-600"
                  : "text-safety"
              }`}
            >
              {overBudget
                ? `${formatMoney(Math.abs(remaining))} over budget`
                : `${formatMoney(remaining)} remaining`}
            </p>

            {cart.eta_minutes !== null &&
              cart.eta_minutes !== undefined && (
                <div className="flex items-center justify-between rounded-xl bg-canvas p-3 text-xs">
                  <span className="flex items-center gap-1.5">
                    <Clock3
                      size={15}
                      className="text-twiggy-600"
                    />
                    Estimated delivery
                  </span>

                  <span className="font-semibold">
                    {cart.eta_minutes} min
                  </span>
                </div>
              )}

            {cart.violations.length > 0 && (
              <div className="space-y-2 rounded-xl bg-red-50 p-3 text-xs text-red-700">
                {cart.violations.map((violation, index) => (
                  <p key={index}>
                    {violationText(violation)}
                  </p>
                ))}
              </div>
            )}

            {cart.can_checkout &&
              cart.items.length > 0 && (
                <div className="flex items-center gap-2 text-xs text-safety">
                  <ShieldCheck size={17} />

                  Cart checks passed
                </div>
              )}

            <div className="flex items-center justify-between border-t border-line pt-4">
              <span className="text-sm font-semibold">
                Total
              </span>

              <span className="text-2xl font-bold">
                {formatMoney(total)}
              </span>
            </div>

            <button
              type="button"
              disabled={
                locked ||
                !cart.can_checkout ||
                cart.items.length === 0
              }
              onClick={onPreview}
              className="btn-primary w-full"
            >
              {updating ? (
                <LoaderCircle
                  className="animate-spin"
                  size={17}
                />
              ) : (
                "Preview order"
              )}
            </button>

            {cart.items.length > 0 && (
              <button
                type="button"
                disabled={locked}
                className="w-full py-2 text-xs font-medium text-muted hover:text-red-600"
                onClick={() => {
                  if (
                    window.confirm(
                      "Remove all items from your cart?",
                    )
                  ) {
                    onMutate({ operation: "clear" });
                  }
                }}
              >
                Clear cart
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
