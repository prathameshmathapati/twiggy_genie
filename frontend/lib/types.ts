export type CartLine = { dish_id: string; name: string; unit_price: number; quantity: number; line_total?: number };

export type Cart = {
  restaurant_name: string | null;
  lines: CartLine[];
  subtotal: number;
  eta_minutes: number | null;
  needs_second_confirmation: boolean;
  second_confirmation_reasons: string[];
  problems: string[];
};

export type Order = {
  order_id: string;
  restaurant_name: string;
  status: string;
  lines: CartLine[];
  total: number;
  eta_minutes: number;
  can_cancel: boolean;
};

export type Preview = {
  confirmation_id: string;
  total: number;
  second_confirmation?: boolean;
  restaurant_name?: string;
  lines?: CartLine[];
  eta_minutes?: number;
  delivery_address?: { line1: string; city: string };
  second_confirmation_reasons?: string[];
};

export type Profile = {
  name: string;
  email: string | null;
  diet: string;
  allergens: string[];
  default_budget: number | null;
  city: string;
};

export type ChatEvent =
  | { type: "conversation"; conversation_id: string }
  | { type: "text"; text: string }
  | { type: "tool_call"; name: string; input: Record<string, unknown> }
  | { type: "tool_result"; name: string; ok: boolean; summary: string }
  | ({ type: "preview" } & Preview)
  | { type: "order"; order: Order }
  | { type: "error"; message: string }
  | { type: "done" };

export const DIETS = ["veg", "jain", "eggetarian", "nonveg"];
export const ALLERGENS = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"];
export const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

export type Dish = {
  dish_id: string;
  name: string;
  price: number;
  veg_type: "veg" | "egg" | "nonveg";
  spice_level: number;
  rating: number;
  eta_minutes: number;
  eligible: boolean;
  ineligible_reasons: string[];
};

export type Restaurant = {
  restaurant_id: string;
  name: string;
  cuisine: string;
  city: string;
  rating: number;
  eta_minutes: number;
  distance_km: number;
  is_open: boolean;
  deliverable: boolean;
  dishes: Dish[];
};

export type Suggestions = {
  meal: string;
  reason: string;
  items: { dish: Dish; restaurant_id: string; restaurant_name: string }[];
};

export type SearchResult = { delivery_city: string; total_restaurants: number; restaurants: Restaurant[] };

export type View = "home" | "explore" | "chat" | "orders" | "profile";

export type Address = { id: number; line1: string; city: string; is_default: boolean };
