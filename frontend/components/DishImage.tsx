"use client";

import { useState } from "react";
import { photo } from "@/lib/food";

type Props = { dish: string; width?: number; height?: number; className?: string };

/** The dish's photo, or a warm blank tile if there is none or it does not load. */
export function DishImage({ dish, width = 600, height = 420, className = "" }: Props) {
  const [failed, setFailed] = useState<string | null>(null);
  const src = photo(dish, width, height);
  if (!src || failed === src) {
    return <div aria-hidden className={`bg-gradient-to-br from-orange-100 to-amber-200 ${className}`} />;
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={src}
      alt={dish}
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setFailed(src)}
      className={`bg-stone-100 object-cover ${className}`}
    />
  );
}
