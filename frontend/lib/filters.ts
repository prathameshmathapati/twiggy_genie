import { baseName } from "./food";
import type { Dish } from "./types";

export type Filter = { label: string; photo: string; params: Record<string, string> };

/** What narrows a list on top of its category: any number of switches, and one food type. */
export type Refine = { vegType: "" | Dish["veg_type"]; extras: string[] };

export const NO_REFINE: Refine = { vegType: "", extras: [] };

export const EXTRAS: { label: string; params: Record<string, string> }[] = [
  { label: "Under 30 min", params: { max_eta_minutes: "30" } },
  { label: "Under ₹250", params: { max_price: "250" } },
  { label: "Spicy", params: { min_spice: "4" } },
  { label: "Rated 4+", params: { min_rating: "4" } },
];

const FOOD_TYPES: { value: Refine["vegType"]; label: string }[] = [
  { value: "", label: "All" },
  { value: "veg", label: "Veg" },
  { value: "egg", label: "Egg" },
  { value: "nonveg", label: "Non-veg" },
];

/** The food types worth offering: a vegetarian has nothing to choose between. */
export function foodTypes(diet: string | undefined) {
  if (diet === "nonveg") return FOOD_TYPES;
  if (diet === "eggetarian") return FOOD_TYPES.filter((type) => type.value !== "nonveg");
  return [];
}

export function searchParams(category: Filter | null, { vegType, extras }: Refine): Record<string, string> {
  const chosen = EXTRAS.filter((extra) => extras.includes(extra.label));
  return Object.assign({}, category?.params, ...chosen.map((e) => e.params), vegType && { veg_type: vegType });
}

/** The same filters applied to one dish of an open menu. Rating and cuisine belong to the restaurant. */
export function dishMatches(dish: Dish, params: Record<string, string>): boolean {
  return (
    (!params.veg_type || dish.veg_type === params.veg_type) &&
    (!params.dish_name || nameMatches(dish, params.dish_name)) &&
    (!params.max_price || dish.price <= Number(params.max_price)) &&
    (!params.min_spice || dish.spice_level >= Number(params.min_spice)) &&
    (!params.max_eta_minutes || dish.eta_minutes <= Number(params.max_eta_minutes))
  );
}

export function nameMatches(dish: Dish, query: string): boolean {
  const name = dish.name.toLowerCase();
  return query.toLowerCase().split(/\s+/).every((word) => name.includes(word));
}

export const sizeOf = (dish: Dish) => dish.name.match(/\((Regular|Large|Combo|Special)\)$/)?.[1] ?? "Standard";

/** A menu lists one dish many times over. Put its sizes together, without exact repeats. */
export function groupDishes(dishes: Dish[]): Dish[][] {
  const groups = new Map<string, Map<string, Dish>>();
  for (const dish of dishes) {
    const key = `${baseName(dish.name)}|${dish.veg_type}`;
    const variants = groups.get(key) ?? new Map<string, Dish>();
    groups.set(key, variants);
    const same = `${sizeOf(dish)}|${dish.price}|${dish.spice_level}|${dish.ineligible_reasons.join()}`;
    const kept = variants.get(same);
    if (!kept || dish.eta_minutes < kept.eta_minutes) variants.set(same, dish);
  }
  return [...groups.values()].map((variants) =>
    [...variants.values()].sort((a, b) => a.price - b.price || sizeOf(a).localeCompare(sizeOf(b))),
  );
}
