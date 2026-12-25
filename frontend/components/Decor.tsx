import { DishImage } from "./DishImage";

/** A zig-zag flourish beside a heading. */
export function Squiggle({ className = "" }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 96 24" className={className} fill="none" strokeWidth="1.5" strokeLinecap="round">
      <path d="M2 8 14 16 26 8 38 16 50 8 62 16 74 8" className="stroke-leaf" />
      <path d="M22 4 34 12 46 4 58 12 70 4 82 12 94 4" className="stroke-gold" />
    </svg>
  );
}

/** A round dish photo inside thin, slightly off-centre rings. */
export function Plate({ dish, className = "" }: { dish: string; className?: string }) {
  return (
    <div className={`relative aspect-square ${className}`}>
      <span aria-hidden className="absolute inset-0 rounded-full border border-gold/70" />
      <span aria-hidden className="absolute inset-0 -translate-x-3 translate-y-2 scale-95 rounded-full border border-leaf/50" />
      <span aria-hidden className="absolute inset-3 translate-x-3 rounded-full border border-dashed border-leaf/40" />
      <DishImage
        dish={dish}
        width={720}
        height={720}
        className="absolute inset-[9%] size-[82%] rounded-full shadow-2xl shadow-black/60"
      />
    </div>
  );
}
