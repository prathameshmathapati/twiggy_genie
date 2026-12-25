"use client";

import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { searchParams, type Filter, type Refine } from "@/lib/filters";
import { baseName, covers } from "@/lib/food";
import type { Dish, Restaurant, SearchResult } from "@/lib/types";
import { DishCard, RestaurantCard } from "./Cards";
import { DishImage } from "./DishImage";
import { FoodTypes } from "./FilterBar";
import { Icon } from "./Icons";

export const CATEGORIES: Filter[] = [
  { label: "Biryani", photo: "Veg Dum Biryani", params: { dish_name: "biryani" } },
  { label: "Dosa", photo: "Mysore Masala Dosa", params: { dish_name: "dosa" } },
  { label: "Paneer", photo: "Paneer Butter Masala", params: { dish_name: "paneer" } },
  { label: "Chinese", photo: "Veg Hakka Noodles", params: { cuisine: "Chinese" } },
  { label: "Street food", photo: "Pav Bhaji", params: { cuisine: "Street Food" } },
  { label: "Healthy", photo: "Quinoa Salad", params: { cuisine: "Healthy" } },
  { label: "Desserts", photo: "Chocolate Brownie", params: { cuisine: "Desserts" } },
  { label: "Under 30 min", photo: "Vada Pav", params: {} }, // a switch on the Explore page
];

export type DishActions = {
  onAdd: (dish: Dish) => void;
  onChat: (dish: Dish, restaurant: Restaurant) => void;
};

type Props = DishActions & {
  token: string;
  version: number;
  diet: string | undefined;
  refine: Refine;
  onRefine: (refine: Refine) => void;
  onAsk: (text: string) => void;
  onBrowse: (filter: Filter) => void;
  onOpen: (restaurantId: string) => void;
};

export function HomeView(props: Props) {
  const { token, version, diet, refine, onRefine, onAsk, onBrowse, onOpen, onAdd, onChat } = props;
  const [restaurants, setRestaurants] = useState<Restaurant[] | null>(null);
  const [error, setError] = useState("");
  const [craving, setCraving] = useState("");

  const { vegType } = refine;

  useEffect(() => {
    let current = true;
    const params = new URLSearchParams({
      limit: "12",
      dishes_per_restaurant: "6",
      ...searchParams(null, { vegType, extras: [] }),
    });
    api<SearchResult>(`/api/restaurants?${params}`, token).then(
      (result) => current && (setRestaurants(result.restaurants), setError("")),
      (e) => current && setError(e.message),
    );
    return () => void (current = false);
  }, [token, version, vegType]);

  const featured = restaurants?.slice(0, 4) ?? [];
  const featuredCovers = covers(featured);

  // One of each kind of dish, so the grid is not six dosas.
  const popular: { dish: Dish; restaurant: Restaurant }[] = [];
  const seen = new Set<string>();
  for (let rank = 0; rank < 6 && popular.length < 8; rank++) {
    for (const restaurant of restaurants ?? []) {
      const dish = restaurant.dishes[rank];
      if (dish && popular.length < 8 && !seen.has(baseName(dish.name))) {
        seen.add(baseName(dish.name));
        popular.push({ dish, restaurant });
      }
    }
  }

  function ask(event: FormEvent) {
    event.preventDefault();
    if (craving.trim()) onAsk(craving.trim());
    setCraving("");
  }

  return (
    <div className="space-y-9">
      <section className="relative overflow-hidden rounded-[2rem] bg-gradient-to-br from-orange-600 via-orange-500 to-amber-400 p-6 text-white sm:p-9">
        <div className="relative z-10 max-w-xl">
          <h1 className="text-3xl leading-tight font-extrabold sm:text-4xl">Craving something? Just say it.</h1>
          <p className="mt-2 text-sm text-orange-50">
            Genie finds it, fills your cart, and orders only when you say yes.
          </p>
          <form onSubmit={ask} className="mt-5 flex gap-2 rounded-2xl bg-white p-2 shadow-lg">
            <input
              value={craving}
              onChange={(e) => setCraving(e.target.value)}
              maxLength={1000}
              placeholder="Something spicy under ₹300…"
              aria-label="Tell Genie what you want"
              className="min-w-0 flex-1 px-3 text-sm text-stone-900 outline-none"
            />
            <button className="btn flex items-center gap-2">
              <Icon name="chat" className="size-4" />
              Ask Genie
            </button>
          </form>
        </div>
        <DishImage
          dish="Veg Thali"
          width={520}
          height={520}
          className="absolute -right-10 -bottom-16 hidden size-72 rounded-full border-8 border-white/30 shadow-2xl xl:block"
        />
      </section>

      <section>
        <h2 className="heading">Explore categories</h2>
        <div className="mt-3 flex gap-3 overflow-x-auto pt-1 pb-2 [scrollbar-width:none]">
          {CATEGORIES.map((category) => (
            <button
              key={category.label}
              onClick={() => onBrowse(category)}
              className="flex w-28 shrink-0 flex-col items-center gap-2 rounded-3xl bg-white p-3 text-xs font-semibold shadow-sm ring-1 ring-stone-100 transition hover:-translate-y-1 hover:shadow-lg"
            >
              <DishImage dish={category.photo} width={160} height={160} className="size-16 rounded-full" />
              {category.label}
            </button>
          ))}
        </div>
      </section>

      <FoodTypes diet={diet} refine={refine} onRefine={onRefine} />

      {error && (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
      {!restaurants && !error && <p className="text-sm text-stone-500">Finding food near you…</p>}
      {restaurants && !restaurants.length && (
        <p className="text-sm text-stone-500">Nothing open delivers to your city for your diet right now.</p>
      )}

      {!!restaurants?.length && (
        <>
          <section>
            <h2 className="heading">Featured restaurants</h2>
            <div className="mt-3 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {featured.map((restaurant, i) => (
                <RestaurantCard
                  key={restaurant.restaurant_id}
                  restaurant={restaurant}
                  cover={featuredCovers[i]}
                  onOpen={() => onOpen(restaurant.restaurant_id)}
                />
              ))}
            </div>
          </section>
          <section>
            <h2 className="heading">Popular near you</h2>
            <div className="mt-3 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {popular.map(({ dish, restaurant }) => (
                <DishCard
                  key={dish.dish_id}
                  dish={dish}
                  restaurant={restaurant.name}
                  onAdd={() => onAdd(dish)}
                  onChat={() => onChat(dish, restaurant)}
                />
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
