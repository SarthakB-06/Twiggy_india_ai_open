import {
  CheckCircle2,
  XCircle,
  LoaderCircle,
  ChevronDown,
  Wrench,
  Clock3,
  CircleAlert,
} from "lucide-react";

import type { ToolCall } from "../../types/chat";

const TOOL_TITLES: Record<string, string> = {
  search_restaurants: "Searching restaurants",
  get_menu: "Checking menu options",
  add_to_cart: "Updating your cart",
  view_cart: "Checking your cart",
  preview_order: "Preparing order preview",
  place_order: "Submitting confirmed order",
  track_order: "Checking delivery status",
  cancel_order: "Cancelling order",
  propose_budget_change: "Requesting budget approval",
};

function asRecord(value: unknown):
  Record<string, unknown> | null {
  return value &&
    typeof value === "object" &&
    !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

interface DishCandidate {
  key: string;
  name: string;
  restaurant?: string;
  price?: number;
  eta?: number;
}

function extractCandidates(
  result: unknown,
): DishCandidate[] {
  const envelope = asRecord(result);
  const data = asRecord(envelope?.data);

  if (!data) return [];

  const candidates: DishCandidate[] = [];

  function append(
    items: unknown,
    restaurant?: string,
  ) {
    if (!Array.isArray(items)) return;

    for (const raw of items) {
      const dish = asRecord(raw);

      if (
        !dish ||
        typeof dish.name !== "string" ||
        dish.eligible === false
      ) {
        continue;
      }

      candidates.push({
        key: String(
          dish.id || `${dish.name}-${candidates.length}`,
        ),

        name: dish.name,
        restaurant,

        price:
          typeof dish.price === "number"
            ? dish.price
            : undefined,

        eta:
          typeof dish.eta_minutes === "number"
            ? dish.eta_minutes
            : undefined,
      });
    }
  }

  if (Array.isArray(data.restaurants)) {
    for (const raw of data.restaurants) {
      const restaurant = asRecord(raw);

      if (!restaurant) continue;

      append(
        restaurant.matching_dishes,
        typeof restaurant.name === "string"
          ? restaurant.name
          : undefined,
      );
    }
  }

  append(data.dishes);

  return candidates.slice(0, 6);
}

function ToolResult({ tool }: { tool: ToolCall }) {
  const candidates =
    tool.name === "search_restaurants" ||
    tool.name === "get_menu"
      ? extractCandidates(tool.result)
      : [];

  if (candidates.length === 0) {
    return null;
  }

  return (
    <div className="mt-3 space-y-2">
      <p className="text-xs font-medium text-muted">
        Dishes returned by MCP
      </p>

      {candidates.map((dish, index) => (
        <div
          key={`${dish.key}-${index}`}
          className="rounded-xl border border-line bg-white p-3"
        >
          <p className="text-sm font-medium text-ink">
            {dish.name}
          </p>

          {dish.restaurant && (
            <p className="mt-0.5 text-xs text-muted">
              {dish.restaurant}
            </p>
          )}

          <div className="mt-2 flex flex-wrap items-center gap-3 text-xs">
            {dish.price !== undefined && (
              <span className="font-semibold text-twiggy-700">
                ₹{dish.price}
              </span>
            )}

            {dish.eta !== undefined && (
              <span className="flex items-center gap-1 text-muted">
                <Clock3 size={13} />
                {dish.eta} min
              </span>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function ToolTrace({
  tools,
}: {
  tools: ToolCall[];
}) {
  if (!tools.length) return null;

  const running = tools.some(
    (tool) => tool.status === "running",
  );

  return (
    <details
    open
    className="group my-3 rounded-xl border border-line bg-white"
    >
      <summary className="flex cursor-pointer list-none items-center gap-2 p-3 text-sm">
        {running ? (
          <LoaderCircle
            size={16}
            className="animate-spin text-twiggy-600"
          />
        ) : (
          <Wrench size={16} className="text-muted" />
        )}

        <span className="font-medium">
          {tools.length} MCP tool{" "}
          {tools.length === 1 ? "call" : "calls"}
        </span>

        <ChevronDown
          size={16}
          className="ml-auto text-muted group-open:rotate-180"
        />
      </summary>

      <div className="space-y-3 border-t border-line p-3">
        {tools.map((tool) => (
          <div key={tool.id} className="flex gap-3">
            <div className="mt-0.5 shrink-0">
              {tool.status === "running" ? (
                <LoaderCircle
                  size={17}
                  className="animate-spin text-twiggy-600"
                />
              ) : tool.status === "success" ? (
                <CheckCircle2
                  size={17}
                  className="text-safety"
                />
              ) : tool.status === "interrupted" ? (
                <CircleAlert
                  size={17}
                  className="text-amber-600"
                />
              ) : (
                <XCircle
                  size={17}
                  className="text-red-500"
                />
              )}
            </div>

            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium">
                {TOOL_TITLES[tool.name] || tool.name}
              </p>

              <code className="break-all text-xs text-muted">
                {tool.name}
              </code>

              <ToolResult tool={tool} />
            </div>
          </div>
        ))}
      </div>
    </details>
  );
}