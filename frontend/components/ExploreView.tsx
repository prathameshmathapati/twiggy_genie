"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { dishMatches, EXTRAS, groupDishes, nameMatches, NO_REFINE, searchParams, type Filter, type Refine } from "@/lib/filters";
import { covers } from "@/lib/food";
import type { Restaurant, SearchResult } from "@/lib/types";
import { DishGroupCard, RestaurantCard } from "./Cards";
import { chip, Extras, FoodTypes } from "./FilterBar";
import { CATEGORIES, type DishActions } from "./HomeView";
import { Icon } from "./Icons";

// "Under 30 min" is one of the switches, so it can be combined with a category.
const KINDS = CATEGORIES.filter((category) => !EXTRAS.some((extra) => extra.label === category.label));

type Props = DishActions & {
  token: string;
  version: number;
  diet: string | undefined;
  refine: Refine;
  onRefine: (refine: Refine) => void;
  filter: Filter | null;
  restaurantId: string | null;
  onFilter: (filter: Filter | null) => void;
  onOpen: (restaurantId: string | null) => void;
};

export function ExploreView(props: Props) {
  const { token, version, diet, refine, onRefine, filter, restaurantId, onFilter, onOpen, onAdd, onChat } = props;
  const [found, setFound] = useState<SearchResult | null>(null);
  const [menu, setMenu] = useState<Restaurant | null>(null);
  const [error, setError] = useState("");
  const [wholeMenu, setWholeMenu] = useState(false);
  const params = searchParams(filter, refine);
  const query = new URLSearchParams({ limit: "24", dishes_per_restaurant: "8", ...params }).toString();

  useEffect(() => {
    let current = true; // a slow earlier search must not replace a newer one
    api<SearchResult>(`/api/restaurants?${query}`, token).then(
      (result) => current && (setFound(result), setError("")),
      (e) => current && setError(e.message),
    );
    return () => void (current = false);
  }, [token, version, query]);

  useEffect(() => setWholeMenu(false), [restaurantId, query]);

  // The old menu stays on screen while it reloads: blanking it after "Add" threw the page back to the top.
  useEffect(() => {
    if (!restaurantId) return;
    let current = true;
    api<Restaurant>(`/api/restaurants/${restaurantId}/menu`, token).then(
      (result) => current && (setMenu(result), setError("")),
      (e) => current && setError(e.message),
    );
    return () => void (current = false);
  }, [token, version, restaurantId]);

  const alert = error && (
    <p role="alert" className="text-sm text-red-700">
      {error}
    </p>
  );

  const narrowed =
    refine.vegType || refine.extras.some((x) => x !== "Rated 4+") || params.query || params.dish_name;

  if (restaurantId) {
    const shown = menu?.restaurant_id === restaurantId ? menu : null;
    let matching = shown?.dishes.filter((dish) => dishMatches(dish, params)) ?? [];
    // A search for a restaurant's name matches no dish: then it says nothing about the menu.
    const named = params.query ? matching.filter((dish) => nameMatches(dish, params.query)) : [];
    if (named.length) matching = named;
    const listed = shown ? (wholeMenu || !matching.length ? shown.dishes : matching) : [];
    const groups = groupDishes(listed).sort(
      (a, b) => Number(b.some((d) => d.eligible)) - Number(a.some((d) => d.eligible)),
    );
    const open = shown ? shown.is_open && shown.deliverable : false;
    return (
      <div className="space-y-4">
        <button className="btn-quiet flex items-center gap-1" onClick={() => onOpen(null)}>
          <Icon name="back" className="size-4" />
          All restaurants
        </button>
        {alert}
        {!shown && !error && <p className="text-sm text-stone-500">Loading the menu…</p>}
        {shown && (
          <>
            <div>
              <h1 className="text-2xl font-extrabold">{shown.name}</h1>
              <p className="text-sm text-stone-500">
                {shown.cuisine} · ★ {shown.rating} · {shown.distance_km} km
                {!shown.is_open && " · closed now"}
                {!shown.deliverable && " · does not deliver to your city"}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <FoodTypes diet={diet} refine={refine} onRefine={onRefine} />
              <Extras refine={refine} onRefine={onRefine} />
            </div>
            {narrowed && (
              <p className="text-sm text-stone-600">
                {!matching.length
                  ? "No dish here matches your filters, so this is the whole menu."
                  : wholeMenu
                    ? "Showing the whole menu."
                    : "Showing the dishes that match your filters."}{" "}
                {matching.length > 0 && matching.length < shown.dishes.length && (
                  <button className="font-semibold text-orange-700 underline" onClick={() => setWholeMenu(!wholeMenu)}>
                    {wholeMenu ? "Show matches only" : "Show the whole menu"}
                  </button>
                )}
              </p>
            )}
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {groups.map((variants) => (
                <DishGroupCard
                  key={variants[0].dish_id}
                  variants={variants.map((d) => ({ ...d, eligible: d.eligible && open }))}
                  restaurant={shown.name}
                  onAdd={onAdd}
                  onChat={(dish) => onChat(dish, shown)}
                />
              ))}
            </div>
          </>
        )}
      </div>
    );
  }

  const photos = covers(found?.restaurants ?? []);
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-extrabold">{filter ? filter.label : "Explore restaurants"}</h1>
      <div className="flex flex-wrap gap-2">
        {[null, ...KINDS].map((option) => {
          const on = (filter?.label ?? "") === (option?.label ?? "");
          return (
            <button key={option?.label ?? "All"} onClick={() => onFilter(option)} aria-pressed={on} className={chip(on)}>
              {option?.label ?? "All"}
            </button>
          );
        })}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <FoodTypes diet={diet} refine={refine} onRefine={onRefine} />
        <Extras refine={refine} onRefine={onRefine} />
        {(filter || refine.vegType || refine.extras.length > 0) && (
          <button
            className="text-sm font-semibold text-orange-700 underline"
            onClick={() => (onFilter(null), onRefine(NO_REFINE))}
          >
            Clear filters
          </button>
        )}
      </div>
      {alert}
      {found && !found.restaurants.length && <p className="text-sm text-stone-500">Nothing matched. Try another filter.</p>}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {found?.restaurants.map((restaurant, i) => (
          <RestaurantCard
            key={restaurant.restaurant_id}
            restaurant={restaurant}
            cover={photos[i]}
            onOpen={() => onOpen(restaurant.restaurant_id)}
          />
        ))}
      </div>
    </div>
  );
}
