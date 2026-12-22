"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { covers } from "@/lib/food";
import type { Restaurant, SearchResult } from "@/lib/types";
import { DishCard, RestaurantCard } from "./Cards";
import { CATEGORIES, type DishActions, type Filter } from "./HomeView";
import { Icon } from "./Icons";

const MORE: Filter[] = [
  { label: "Under ₹250", photo: "", params: { max_price: "250" } },
  { label: "Spicy", photo: "", params: { min_spice: "4" } },
  { label: "Rated 4+", photo: "", params: { min_rating: "4" } },
];

type Props = DishActions & {
  token: string;
  version: number;
  filter: Filter | null;
  restaurantId: string | null;
  onFilter: (filter: Filter | null) => void;
  onOpen: (restaurantId: string | null) => void;
};

export function ExploreView({ token, version, filter, restaurantId, onFilter, onOpen, onAdd, onChat }: Props) {
  const [found, setFound] = useState<SearchResult | null>(null);
  const [menu, setMenu] = useState<Restaurant | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true; // a slow earlier search must not replace a newer one
    const params = new URLSearchParams({ limit: "24", dishes_per_restaurant: "8", ...filter?.params });
    api<SearchResult>(`/api/restaurants?${params}`, token).then(
      (result) => current && (setFound(result), setError("")),
      (e) => current && setError(e.message),
    );
    return () => void (current = false);
  }, [token, version, filter]);

  useEffect(() => {
    setMenu(null);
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

  if (restaurantId) {
    return (
      <div className="space-y-4">
        <button className="btn-quiet flex items-center gap-1" onClick={() => onOpen(null)}>
          <Icon name="back" className="size-4" />
          All restaurants
        </button>
        {alert}
        {!menu && !error && <p className="text-sm text-stone-500">Loading the menu…</p>}
        {menu && (
          <>
            <div>
              <h1 className="text-2xl font-extrabold">{menu.name}</h1>
              <p className="text-sm text-stone-500">
                {menu.cuisine} · ★ {menu.rating} · {menu.distance_km} km
                {!menu.is_open && " · closed now"}
                {!menu.deliverable && " · does not deliver to your city"}
              </p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {[...menu.dishes].sort((a, b) => Number(b.eligible) - Number(a.eligible)).map((dish) => (
                <DishCard
                  key={dish.dish_id}
                  dish={{ ...dish, eligible: dish.eligible && menu.is_open && menu.deliverable }}
                  restaurant={menu.name}
                  onAdd={() => onAdd(dish)}
                  onChat={() => onChat(dish, menu)}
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
        {[null, ...CATEGORIES, ...MORE].map((option) => {
          const on = (filter?.label ?? "") === (option?.label ?? "");
          return (
            <button
              key={option?.label ?? "All"}
              onClick={() => onFilter(option)}
              aria-pressed={on}
              className={`rounded-full px-4 py-1.5 text-sm font-medium ring-1 ${
                on ? "bg-orange-600 text-white ring-orange-600" : "bg-white ring-stone-200 hover:ring-orange-400"
              }`}
            >
              {option?.label ?? "All"}
            </button>
          );
        })}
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
