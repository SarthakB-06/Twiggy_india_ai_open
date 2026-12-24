export interface CartItem {
  id: string;
  restaurant_id?: string;

  name: string;
  veg_type: string;
  jain_friendly: boolean;

  allergens: string[];
  spice_level: number;

  price: number;
  quantity: number;
  line_total: number;

  eta_minutes?: number | null;
  eligible: boolean;
  violations: unknown[];
}

export interface CartResponse {
  revision: number;

  restaurant_id: string | null;
  restaurant_name: string | null;

  items: CartItem[];

  total: number;
  total_paise: number;

  budget: number;
  budget_paise: number;

  item_count: number;

  requested_diet?: string | null;
  exclude_allergens: string[];

  max_eta_minutes?: number | null;
  eta_minutes: number | null;

  violations: unknown[];
  can_checkout: boolean;
}

export type CartMutation =
  | {
      operation: "set_quantity";
      dish_id: string;
      quantity: number;
    }
  | {
      operation: "remove";
      dish_id: string;
    }
  | {
      operation: "clear";
    };

export type OrderStatus =
  | "PLACED"
  | "ACCEPTED"
  | "PREPARING"
  | "OUT_FOR_DELIVERY"
  | "DELIVERED"
  | "CANCELLED";

export interface OrderResponse {
  id?: string;
  order_id?: string;

  restaurant_name?: string;
  status: OrderStatus;

  total?: number;
  total_paise?: number;

  eta_minutes?: number;
  created_at?: string;
  estimated_delivery_at?: string;

  items?: {
    name?: string;
    dish_name?: string;
    quantity: number;
    line_total?: number;
  }[];
}