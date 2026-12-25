"use client";

import { useState } from "react";
import { sizeOf } from "@/lib/filters";
import { baseName } from "@/lib/food";
import type { Dish, Restaurant } from "@/lib/types";
import { DishImage } from "./DishImage";
import { Icon } from "./Icons";

export function VegMark({ type }: { type: Dish["veg_type"] }) {
  const colour = type === "veg" ? "border-green-600 bg-green-600" : type === "egg" ? "border-amber-500 bg-amber-500" : "border-red-600 bg-red-600";
  return (
    <span title={type === "nonveg" ? "non-veg" : type} className={`inline-grid size-3.5 shrink-0 place-items-center rounded-sm border ${colour.split(" ")[0]}`}>
      <span className={`size-1.5 rounded-full ${colour.split(" ")[1]}`} />
    </span>
  );
}

type DishProps = {
  dish: Dish;
  restaurant: string;
  onAdd: () => void;
  onChat: () => void;
  /** The same dish in other sizes; the card shows the one picked. */
  variants?: Dish[];
  onPick?: (dishId: string) => void;
};

/** One card for a dish however many times the menu lists it. */
export function DishGroupCard({
  variants,
  restaurant,
  onAdd,
  onChat,
}: {
  variants: Dish[];
  restaurant: string;
  onAdd: (dish: Dish) => void;
  onChat: (dish: Dish) => void;
}) {
  const [picked, setPicked] = useState("");
  const dish = variants.find((v) => v.dish_id === picked) ?? variants.find((v) => v.eligible) ?? variants[0];
  return (
    <DishCard
      dish={dish}
      restaurant={restaurant}
      variants={variants}
      onPick={setPicked}
      onAdd={() => onAdd(dish)}
      onChat={() => onChat(dish)}
    />
  );
}

export function DishCard({ dish, restaurant, onAdd, onChat, variants = [], onPick }: DishProps) {
  const many = variants.length > 1;
  const option = (v: Dish) => {
    const label = `${sizeOf(v)} · ₹${v.price}`;
    const twin = variants.some((o) => o !== v && sizeOf(o) === sizeOf(v) && o.price === v.price);
    return twin ? `${label} · spice ${v.spice_level}` : label;
  };
  return (
    <article className="group flex flex-col overflow-hidden rounded-3xl bg-white shadow-sm ring-1 ring-stone-100 transition hover:-translate-y-1 hover:shadow-xl">
      <div className="relative aspect-[4/3] overflow-hidden">
        <DishImage
          dish={dish.name}
          className={`size-full transition duration-500 group-hover:scale-105 ${dish.eligible ? "" : "grayscale"}`}
        />
        <span className="absolute top-3 right-3 flex items-center gap-1 rounded-full bg-white/95 px-2.5 py-1 text-xs font-semibold text-sky-700">
          <Icon name="clock" className="size-3.5" />
          {dish.eta_minutes} min
        </span>
        {dish.spice_level >= 4 && (
          <span className="absolute top-3 left-3 rounded-full bg-orange-600 px-2.5 py-1 text-xs font-semibold text-white">
            Spicy
          </span>
        )}
      </div>
      <div className="flex flex-1 flex-col p-4">
        <h3 className="flex items-start gap-2 font-semibold leading-snug">
          <span className="mt-0.5">
            <VegMark type={dish.veg_type} />
          </span>
          {many ? baseName(dish.name) : dish.name}
        </h3>
        <p className="mt-1 text-xs text-stone-500">{restaurant}</p>
        {!dish.eligible && <p className="mt-1 text-xs text-red-700">{dish.ineligible_reasons.join(" ")}</p>}
        {many && (
          <select
            className="field mt-2 py-1.5"
            value={dish.dish_id}
            onChange={(e) => onPick?.(e.target.value)}
            aria-label={`Size of ${baseName(dish.name)}`}
          >
            {variants.map((v) => (
              <option key={v.dish_id} value={v.dish_id}>
                {option(v)}
              </option>
            ))}
          </select>
        )}
        <div className="mt-auto flex items-center justify-between gap-2 pt-3">
          <span className="text-lg font-bold">₹{dish.price}</span>
          <span className="flex gap-1.5">
            <button
              className="btn-quiet flex items-center gap-1"
              disabled={!dish.eligible}
              onClick={onChat}
              aria-label={`Order ${dish.name} in chat`}
            >
              <Icon name="chat" className="size-4" />
              Chat
            </button>
            <button className="btn" disabled={!dish.eligible} onClick={onAdd} aria-label={`Add ${dish.name}`}>
              Add
            </button>
          </span>
        </div>
      </div>
    </article>
  );
}

export function RestaurantCard({ restaurant, cover, onOpen }: { restaurant: Restaurant; cover: string; onOpen: () => void }) {
  return (
    <button
      onClick={onOpen}
      className="group overflow-hidden rounded-3xl bg-white text-left shadow-sm ring-1 ring-stone-100 transition hover:-translate-y-1 hover:shadow-xl"
    >
      <div className="relative aspect-[16/10] overflow-hidden">
        <DishImage dish={cover} className="size-full transition duration-500 group-hover:scale-105" />
        <span className="absolute bottom-3 left-3 rounded-full bg-white/95 px-3 py-1 text-xs font-semibold text-orange-700">
          {restaurant.cuisine}
        </span>
      </div>
      <div className="p-4">
        <h3 className="font-semibold">{restaurant.name}</h3>
        <p className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-stone-500">
          <span className="flex items-center gap-1 font-semibold text-stone-800">
            <Icon name="star" className="size-3.5 text-amber-400" />
            {restaurant.rating}
          </span>
          <span className="flex items-center gap-1">
            <Icon name="clock" className="size-3.5" />
            {restaurant.eta_minutes} min
          </span>
          <span className="flex items-center gap-1">
            <Icon name="pin" className="size-3.5" />
            {restaurant.distance_km} km
          </span>
        </p>
      </div>
    </button>
  );
}
