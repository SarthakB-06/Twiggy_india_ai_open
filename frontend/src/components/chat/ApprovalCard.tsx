import {
  ShieldCheck,
  ShoppingBag,
  Wallet,
} from "lucide-react";

import type {
  PendingApproval,
} from "../../types/chat";

interface Props {
  pending: PendingApproval;
  disabled?: boolean;
  onConfirm: () => void;
  onDecline: () => void;
}

export default function ApprovalCard({
  pending,
  disabled,
  onConfirm,
  onDecline,
}: Props) {
  const isBudget = pending.kind === "budget";
  const isOrder = pending.kind === "order";

  // Never create approval controls for an unknown action.
  if (!isBudget && !isOrder) return null;

  const stage = String(pending.stage ?? "").toLowerCase();

  const secondConfirmation =
    stage === "2" ||
    stage === "second" ||
    stage === "second_confirmation";

  const amount = isBudget
    ? pending.amount
    : pending.total;

  return (
    <section className="overflow-hidden rounded-2xl border border-twiggy-100 bg-white shadow-sm">
      <div className="flex items-center gap-3 border-b border-line bg-twiggy-50 p-4">
        <div className="rounded-xl bg-white p-3 text-twiggy-600">
          {isBudget ? (
            <Wallet size={22} />
          ) : (
            <ShoppingBag size={22} />
          )}
        </div>

        <div className="flex-1">
          <h3 className="font-semibold">
            {isBudget
              ? "Budget increase requested"
              : secondConfirmation
                ? "Additional confirmation required"
                : "Ready to order?"}
          </h3>

          <p className="mt-1 text-xs text-muted">
            Your approval is required to proceed.
          </p>
        </div>
      </div>

      <div className="space-y-4 p-4 sm:p-5">
        {typeof amount === "number" && (
          <div>
            <p className="text-xs text-muted">
              {isBudget ? "Proposed budget" : "Order total"}
            </p>

            <p className="mt-1 text-3xl font-bold">
              ₹{amount.toLocaleString("en-IN")}
            </p>
          </div>
        )}

        <div className="flex items-start gap-2 rounded-xl bg-green-50 p-3 text-xs text-safety">
          <ShieldCheck size={18} className="shrink-0" />

          <p>
            Genie will validate the current confirmation
            and applicable constraints on the server before proceeding.
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            className="btn-primary flex-1"
            disabled={disabled}
            onClick={onConfirm}
          >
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