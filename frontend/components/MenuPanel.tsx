"use client";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";

type Dish = { dish_id: string; name: string; price: number; spice_level: number; eligible: boolean; ineligible_reasons: string[] };
type Restaurant = { restaurant_id: string; name: string; cuisine: string; rating: number; eta_minutes: number; dishes: Dish[] };

export function MenuPanel({ token, onChange }: { token: string; onChange: () => void }) {
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<Restaurant[]>([]);
  const [menu, setMenu] = useState<Restaurant | null>(null);
  const [status, setStatus] = useState("");

  async function run(task: () => Promise<void>) {
    setStatus("");
    try {
      await task();
    } catch (problem) {
      setStatus((problem as Error).message);
    }
  }

  const search = (event?: FormEvent) => {
    event?.preventDefault();
    void run(async () => {
      const params = new URLSearchParams({ limit: "8" });
      if (query.trim()) params.set("query", query.trim());
      const result = await api<{ restaurants: Restaurant[] }>(`/api/restaurants?${params}`, token);
      setFound(result.restaurants);
      setMenu(null);
      if (!result.restaurants.length) setStatus("Nothing matched.");
    });
  };

  const open = (id: string) =>
    void run(async () => setMenu(await api<Restaurant>(`/api/restaurants/${id}/menu`, token)));

  const add = (dish: Dish) =>
    void run(async () => {
      await api("/api/cart/items", token, "POST", { dish_id: dish.dish_id, quantity: 1 });
      setStatus(`Added ${dish.name}.`);
      onChange();
    });

  return (
    <details className="card" onToggle={(e) => e.currentTarget.open && !found.length && search()}>
      <summary className="cursor-pointer font-medium">Browse menus</summary>
      <form onSubmit={search} className="mt-3 flex gap-2">
        <input
          className="field"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          maxLength={100}
          placeholder="Dish or restaurant"
          aria-label="Search menus"
        />
        <button className="btn-quiet">Search</button>
      </form>
      {status && <p className="mt-2 text-xs text-stone-600">{status}</p>}
      {menu ? (
        <div className="mt-2 text-sm">
          <button className="text-xs text-orange-700 underline" onClick={() => setMenu(null)}>
            Back to restaurants
          </button>
          <p className="font-medium">{menu.name}</p>
          <ul className="max-h-72 overflow-y-auto">
            {menu.dishes.map((dish) => (
              <li key={dish.dish_id} className="flex items-center justify-between gap-2 py-1">
                <span className={dish.eligible ? "flex-1" : "flex-1 text-stone-400"}>
                  {dish.name}
                  {!dish.eligible && <span className="block text-xs">{dish.ineligible_reasons.join(" ")}</span>}
                </span>
                <span>₹{dish.price}</span>
                <button className="btn-quiet px-2 py-0" disabled={!dish.eligible} onClick={() => add(dish)}>
                  Add
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <ul className="mt-2 space-y-1 text-sm">
          {found.map((r) => (
            <li key={r.restaurant_id}>
              <button className="w-full text-left hover:underline" onClick={() => open(r.restaurant_id)}>
                {r.name}
                <span className="block text-xs text-stone-500">
                  {r.cuisine} · ★ {r.rating} · about {r.eta_minutes} min
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </details>
  );
}
