"use client";

import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { dishMatches, EXTRAS, searchParams, type Filter, type Refine } from "@/lib/filters";
import { baseName, covers } from "@/lib/food";
import type { Dish, Restaurant, SearchResult, Suggestions } from "@/lib/types";
import { DishCard, RestaurantCard } from "./Cards";
import { Plate, Squiggle } from "./Decor";
import { DishImage } from "./DishImage";
import { FoodTypes } from "./FilterBar";
import { Icon, type IconName } from "./Icons";
import { Waking } from "./Waking";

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

// What the popular dishes can be narrowed to without leaving the page.
const TABS: { label: string; icon: IconName }[] = [
  { label: "All dishes", icon: "explore" },
  { label: "Spicy", icon: "flame" },
  { label: "Under ₹250", icon: "rupee" },
  { label: "Under 30 min", icon: "clock" },
];

const STEPS: { icon: IconName; title: string; text: string }[] = [
  { icon: "chat", title: "Say what you want", text: "In English or Hinglish. Genie searches the menus for you." },
  { icon: "orders", title: "Check your order", text: "See every dish and the total. Nothing is placed until you say yes." },
  { icon: "clock", title: "Follow it live", text: "Status updates arrive in the chat, from placed to delivered." },
];

export type DishActions = {
  onAdd: (dish: Dish) => void;
  onChat: (dish: Dish, restaurant: { name: string }) => void;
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
  const [suggested, setSuggested] = useState<Suggestions | null>(null);
  const [error, setError] = useState("");
  const [craving, setCraving] = useState("");
  const [tab, setTab] = useState(TABS[0].label);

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

  // An extra: if it fails, the rest of the page does not need to say so.
  useEffect(() => {
    let current = true;
    api<Suggestions>("/api/suggestions", token).then(
      (result) => current && setSuggested(result),
      () => undefined,
    );
    return () => void (current = false);
  }, [token, version]);

  const featured = restaurants?.slice(0, 4) ?? [];
  const featuredCovers = covers(featured);

  // One of each kind of dish, so the grid is not six dosas.
  const wanted = EXTRAS.find((extra) => extra.label === tab)?.params ?? {};
  const popular: { dish: Dish; restaurant: Restaurant }[] = [];
  const seen = new Set<string>();
  for (let rank = 0; rank < 6 && popular.length < 6; rank++) {
    for (const restaurant of restaurants ?? []) {
      const dish = restaurant.dishes[rank];
      if (dish && popular.length < 6 && !seen.has(baseName(dish.name)) && dishMatches(dish, wanted)) {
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
    <div className="space-y-14">
      <section className="relative grid items-center gap-8 pt-4 lg:grid-cols-[1.1fr_1fr] lg:pt-8">
        <div>
          <h1 className="text-4xl leading-tight font-bold uppercase sm:text-5xl">
            <span className="flex items-center gap-4">
              Craving
              <Squiggle className="w-28 sm:w-36" />
            </span>
            something good?
          </h1>
          <p className="mt-4 text-sm tracking-wide text-sage uppercase">
            Just say it. Genie orders only when you say yes.
          </p>
          <form onSubmit={ask} className="mt-7 flex max-w-lg gap-2 rounded-full bg-panel p-2 ring-1 ring-edge">
            <input
              value={craving}
              onChange={(e) => setCraving(e.target.value)}
              maxLength={1000}
              placeholder="Something spicy under ₹300…"
              aria-label="Tell Genie what you want"
              className="min-w-0 flex-1 rounded-full bg-transparent px-4 text-sm outline-none placeholder:text-sage/60"
            />
            <button className="btn">Ask Genie</button>
          </form>
        </div>
        <Plate dish="Veg Thali" className="mx-auto w-full max-w-[17rem] sm:max-w-sm" />
      </section>

      <section aria-label="Categories" className="flex gap-2.5 overflow-x-auto pb-1 [scrollbar-width:none] lg:grid lg:grid-cols-4">
        {CATEGORIES.map((category) => (
          <button
            key={category.label}
            onClick={() => onBrowse(category)}
            className="flex shrink-0 items-center gap-3 rounded-2xl bg-panel py-2.5 pr-4 pl-2.5 text-sm ring-1 ring-white/5 transition hover:-translate-y-0.5 hover:ring-gold/60"
          >
            <DishImage dish={category.photo} width={120} height={120} className="size-11 rounded-full ring-1 ring-gold/70" />
            {category.label}
          </button>
        ))}
      </section>

      {error && (
        <p role="alert" className="text-sm text-rose-300">
          {error}
        </p>
      )}
      {!restaurants && !error && (
        <div className="space-y-1">
          <p className="text-sm text-sage">Finding food near you…</p>
          <Waking />
        </div>
      )}

      {!!suggested?.items.length && (
        <section aria-labelledby="right-now">
          <h2 id="right-now" className="heading flex items-center gap-3">
            Right for right now
            <Squiggle className="w-20" />
          </h2>
          <p className="mt-1 text-sm text-sage">
            {suggested.reason}
            {suggested.reason.includes("°C") && (
              <a className="ml-2 text-xs underline" href="https://open-meteo.com/" target="_blank" rel="noreferrer">
                Weather by Open-Meteo
              </a>
            )}
          </p>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {suggested.items.map(({ dish, restaurant_name }) => (
              <DishCard
                key={dish.dish_id}
                dish={dish}
                restaurant={restaurant_name}
                onAdd={() => onAdd(dish)}
                onChat={() => onChat(dish, { name: restaurant_name })}
              />
            ))}
          </div>
        </section>
      )}

      <section className="grid gap-6 lg:grid-cols-[15rem_1fr]">
        <div>
          <h2 className="heading flex items-center gap-3">
            <span aria-hidden className="size-4 bg-leaf [clip-path:polygon(0_0,100%_0,100%_100%)]" />
            Popular items
          </h2>
          <div className="mt-4 flex gap-2 overflow-x-auto pb-1 [scrollbar-width:none] lg:flex-col">
            {TABS.map((option) => (
              <button
                key={option.label}
                onClick={() => setTab(option.label)}
                aria-pressed={tab === option.label}
                className={`flex shrink-0 items-center gap-3 rounded-full px-4 py-2.5 text-sm transition ${
                  tab === option.label ? "bg-raised font-semibold" : "text-sage hover:text-cream"
                }`}
              >
                <Icon name={option.icon} className="size-4 text-gold" />
                {option.label}
              </button>
            ))}
          </div>
          <div className="mt-4">
            <FoodTypes diet={diet} refine={refine} onRefine={onRefine} />
          </div>
        </div>
        <div>
          {restaurants && !popular.length && (
            <p className="text-sm text-sage">
              {restaurants.length
                ? "No popular dish matches this right now."
                : "Nothing open delivers to your city for your diet right now."}
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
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
        </div>
      </section>

      {!!restaurants?.length && (
        <section>
          <h2 className="heading flex items-center gap-3">
            Featured restaurants
            <Squiggle className="w-20" />
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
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
      )}

      <section className="grid items-center gap-8 lg:grid-cols-2">
        <div className="relative">
          <span aria-hidden className="dots absolute -right-4 -bottom-4 size-24 text-gold/50" />
          <DishImage dish="Paneer Biryani" width={900} height={650} className="relative aspect-[4/3] w-full rounded-3xl" />
        </div>
        <div>
          <h2 className="heading">How Genie works</h2>
          <ul className="mt-5 space-y-4">
            {STEPS.map((step) => (
              <li key={step.title} className="flex gap-4">
                <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-raised text-gold">
                  <Icon name={step.icon} />
                </span>
                <span>
                  <span className="block font-medium">{step.title}</span>
                  <span className="block text-sm text-sage">{step.text}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </div>
  );
}
