import {
  CheckCircle2,
  Circle,
  ShoppingBag,
  ChefHat,
  Bike,
  PackageCheck,
  LoaderCircle,
  XCircle,
  Radio,
} from "lucide-react";

import { useOrderTracking } from "../../hooks/useOrderTracking";
import { formatMoney } from "../../lib/money";

import type {
  OrderStatus,
} from "../../types/commerce";

const STEPS = [
  {
    status: "PLACED",
    title: "Order placed",
    icon: ShoppingBag,
  },
  {
    status: "ACCEPTED",
    title: "Restaurant accepted",
    icon: CheckCircle2,
  },
  {
    status: "PREPARING",
    title: "Preparing your food",
    icon: ChefHat,
  },
  {
    status: "OUT_FOR_DELIVERY",
    title: "Out for delivery",
    icon: Bike,
  },
  {
    status: "DELIVERED",
    title: "Delivered",
    icon: PackageCheck,
  },
] as const;

const STATUS_LABELS: Record<OrderStatus, string> = {
  PLACED: "Your order has been placed",
  ACCEPTED: "The restaurant has accepted your order",
  PREPARING: "Your food is being prepared",
  OUT_FOR_DELIVERY: "Your food is on its way",
  DELIVERED: "Enjoy your meal!",
  CANCELLED: "Your order has been cancelled",
};

interface Props {
  token: string;
  userId: string;
  orderId: string;
  disabled?: boolean;
  onCancel: (orderId: string) => void;
}

export default function OrderTracker({
  token,
  userId,
  orderId,
  disabled,
  onCancel,
}: Props) {
  const tracking = useOrderTracking(
    token,
    userId,
    orderId,
  );

  const order = tracking.order;

  if (tracking.loading) {
    return (
      <div className="panel flex items-center gap-3 p-4">
        <LoaderCircle
          size={20}
          className="animate-spin text-twiggy-600"
        />

        <p className="text-sm text-muted">
          Loading order status...
        </p>
      </div>
    );
  }

  if (!order) {
    return (
      <div className="panel p-4">
        <p className="text-sm text-red-600">
          {tracking.error || "Order unavailable."}
        </p>
      </div>
    );
  }

  const activeIndex = STEPS.findIndex(
    (step) => step.status === order.status,
  );

  const cancelled = order.status === "CANCELLED";

  const canCancel = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
  ].includes(order.status);

  const total =
    typeof order.total === "number"
      ? order.total
      : typeof order.total_paise === "number"
        ? order.total_paise / 100
        : undefined;

  return (
    <section className="panel overflow-hidden shadow-sm">
      <div className="flex items-center justify-between gap-3 border-b border-line bg-twiggy-50 p-4">
        <div className="flex items-center gap-2">
          <ShoppingBag
            size={19}
            className="text-twiggy-600"
          />

          <h2 className="text-sm font-semibold">
            Latest order
          </h2>
        </div>

        {!tracking.terminal && (
          <span className="flex items-center gap-1.5 text-xs font-medium text-safety">
            <Radio size={15} />

            {tracking.pushConnected
              ? "Live"
              : "Auto-refresh"}
          </span>
        )}
      </div>

      <div className="space-y-5 p-5">
        <div>
          <h3
            aria-live="polite"
            className="text-xl font-bold tracking-tight"
          >
            {STATUS_LABELS[order.status] || order.status}
          </h3>

          {order.restaurant_name && (
            <p className="mt-1 text-sm text-muted">
              {order.restaurant_name}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-canvas p-3">
          <div>
            <p className="text-xs text-muted">
              Order ID
            </p>

            <p
              title={orderId}
              className="mt-1 font-mono text-xs"
            >
              {orderId.slice(0, 8)}
            </p>
          </div>

          {total !== undefined && (
            <div className="text-right">
              <p className="text-xs text-muted">
                Total
              </p>

              <p className="font-semibold">
                {formatMoney(total)}
              </p>
            </div>
          )}
        </div>

        {cancelled ? (
          <div className="flex items-center gap-2 rounded-xl bg-red-50 p-4 text-sm text-red-700">
            <XCircle size={21} />
            Cancelled
          </div>
        ) : (
          <div>
            {STEPS.map((step, index) => {
              const isComplete =
                index < activeIndex ||
                order.status === "DELIVERED";

              const isActive =
                index === activeIndex &&
                order.status !== "DELIVERED";

              return (
                <div
                  key={step.status}
                  className="relative flex min-h-14 items-start gap-3"
                >
                  {index !== STEPS.length - 1 && (
                    <div
                      className={`absolute left-3.75 top-8 h-6 w-0.5 ${
                        isComplete
                          ? "bg-safety"
                          : "bg-line"
                      }`}
                    />
                  )}

                  <div
                    className={`relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
                      isComplete
                        ? "bg-green-100 text-safety"
                        : isActive
                          ? "bg-twiggy-100 text-twiggy-600"
                          : "bg-stone-100 text-stone-400"
                    }`}
                  >
                    {isComplete ? (
                      <CheckCircle2 size={17} />
                    ) : isActive ? (
                      <step.icon size={17} />
                    ) : (
                      <Circle size={15} />
                    )}
                  </div>

                  <div className="pt-1.5">
                    <p
                      className={`text-sm ${
                        isActive
                          ? "font-semibold text-ink"
                          : isComplete
                            ? "text-safety"
                            : "text-muted"
                      }`}
                    >
                      {step.title}
                    </p>

                    {isActive && (
                      <p className="mt-0.5 text-xs text-twiggy-600">
                        In progress
                      </p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {tracking.error && (
          <p className="text-xs text-amber-700">
            Unable to refresh status. Showing the last
            available update.
          </p>
        )}

        {canCancel && (
          <button
            type="button"
            disabled={disabled}
            className="btn-secondary w-full"
            onClick={() => {
              if (
                window.confirm(
                  "Cancel this order?",
                )
              ) {
                onCancel(orderId);
              }
            }}
          >
            Cancel order
          </button>
        )}
      </div>
    </section>
  );
}