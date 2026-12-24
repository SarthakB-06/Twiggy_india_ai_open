import {
  ShieldCheck,
  ShoppingBag,
  Wallet,
  Store,
  Clock3,
  Check,
} from "lucide-react";

import type {
  PendingApproval,
} from "../../types/chat";

import type {
  CartResponse,
} from "../../types/commerce";

import { formatMoney } from "../../lib/money";

interface Props {
  pending: PendingApproval;
  cart?: CartResponse;
  disabled?: boolean;
  onConfirm: () => void;
  onDecline: () => void;
}

export default function ApprovalCard({
  pending,
  cart,
  disabled,
  onConfirm,
  onDecline,
}: Props) {
  const isBudget = pending.kind === "budget";
  const isOrder = pending.kind === "order";

  if (!isBudget && !isOrder) return null;

  const stage = String(
    pending.stage ?? "",
  ).toLowerCase();

  const secondConfirmation =
    stage === "2" ||
    stage === "second" ||
    stage === "second_confirmation";

  const amount = isBudget
    ? pending.amount
    : pending.total ?? cart?.total;

  return (
    <section className="overflow-hidden rounded-2xl border border-twiggy-100 bg-white shadow-sm">

      {/* Header */}
      <div className="flex flex-wrap items-center gap-3 border-b border-line bg-twiggy-50 p-4 sm:p-5">

        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-white text-twiggy-600">
          {isBudget ? (
            <Wallet size={23} />
          ) : (
            <ShoppingBag size={23} />
          )}
        </div>

        <div className="min-w-0 flex-1">
          <h3 className="font-semibold text-ink">
            {isBudget
              ? "Budget increase requested"
              : secondConfirmation
                ? "Additional confirmation required"
                : "Ready to order?"}
          </h3>

          <p className="mt-1 text-xs leading-relaxed text-muted">
            {isBudget
              ? "Review your proposed budget."
              : "Review your items before confirming."}
          </p>
        </div>

        <span className="rounded-full bg-amber-100 px-3 py-1 text-[11px] font-medium text-amber-800">
          Awaiting approval
        </span>
      </div>

      {/* Entire card body uses consistent padding */}
      <div className="space-y-5 p-4 sm:p-6">

        {/* Itemized order */}
        {isOrder && cart && (
          <div className="space-y-4">

            {cart.restaurant_name && (
              <div className="flex items-center gap-2">
                <Store
                  size={17}
                  className="shrink-0 text-muted"
                />

                <p className="text-sm font-semibold">
                  {cart.restaurant_name}
                </p>
              </div>
            )}

            <div className="space-y-3">
              {cart.items.map((item) => (
                <div
                  key={item.id}
                  className="flex items-center gap-3 rounded-xl border border-line p-3"
                >

                  <div className="flex h-10 min-w-10 shrink-0 items-center justify-center rounded-lg bg-canvas px-2 text-sm font-semibold">
                    {item.quantity} ×
                  </div>

                  <div className="min-w-0 flex-1">
                    <p className="break-words text-sm font-medium">
                      {item.name}
                    </p>

                    <p className="mt-1 text-xs text-muted">
                      {formatMoney(item.price)} each
                    </p>
                  </div>

                  <span className="shrink-0 text-sm font-semibold">
                    {formatMoney(item.line_total)}
                  </span>

                </div>
              ))}
            </div>

            {cart.eta_minutes !== null &&
              cart.eta_minutes !== undefined && (
                <div className="flex items-center justify-between gap-2 rounded-xl bg-canvas p-3">

                  <div className="flex items-center gap-2 text-sm text-muted">
                    <Clock3
                      size={17}
                      className="shrink-0 text-twiggy-600"
                    />

                    Estimated delivery
                  </div>

                  <span className="shrink-0 text-sm font-semibold">
                    {cart.eta_minutes} min
                  </span>

                </div>
              )}
          </div>
        )}

        {/* Total */}
        {typeof amount === "number" && (
          <div
            className={
              isOrder && cart
                ? "border-t border-line pt-5"
                : ""
            }
          >
            <p className="text-xs font-medium text-muted">
              {isBudget
                ? "Proposed budget"
                : "Order total"}
            </p>

            <p className="mt-1 text-3xl font-bold tracking-tight">
              {formatMoney(amount)}
            </p>
          </div>
        )}

        {/* Safety status */}
        <div className="flex items-start gap-2.5 rounded-xl bg-green-50 p-3.5 text-xs leading-relaxed text-safety">
          <ShieldCheck size={19} className="shrink-0" />

          <p>
            {isBudget
              ? "Your budget will only change after explicit approval."
              : "Your order will be revalidated before placement."}
          </p>
        </div>

        {/* Actions */}
        <div className="flex gap-3">
          <button
            type="button"
            className="btn-primary flex-1"
            disabled={disabled}
            onClick={onConfirm}
          >
            <Check size={18} />

            {isBudget
              ? "Approve budget"
              : secondConfirmation
                ? "Confirm again"
                : "Confirm order"}
          </button>

          <button
            type="button"
            className="btn-secondary"
            disabled={disabled}
            onClick={onDecline}
          >
            Decline
          </button>
        </div>

      </div>
    </section>
  );
}