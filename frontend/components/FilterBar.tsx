import { EXTRAS, foodTypes, type Refine } from "@/lib/filters";

export const chip = (on: boolean) =>
  `rounded-full px-4 py-1.5 text-sm font-medium ring-1 ${
    on ? "bg-leaf text-night ring-leaf" : "bg-panel ring-edge hover:ring-leaf/60"
  }`;

type Props = { diet: string | undefined; refine: Refine; onRefine: (refine: Refine) => void };

/** Veg or non-veg, where the diet allows both. */
export function FoodTypes({ diet, refine, onRefine }: Props) {
  const types = foodTypes(diet);
  if (!types.length) return null;
  return (
    <div role="group" aria-label="Food type" className="inline-flex rounded-full bg-panel p-1 ring-1 ring-edge">
      {types.map((type) => (
        <button
          key={type.label}
          onClick={() => onRefine({ ...refine, vegType: type.value })}
          aria-pressed={refine.vegType === type.value}
          className={`rounded-full px-3 py-1 text-sm font-medium ${
            refine.vegType === type.value ? "bg-leaf text-night" : "text-sage hover:text-cream"
          }`}
        >
          {type.label}
        </button>
      ))}
    </div>
  );
}

/** Switches that narrow whatever is listed, and can be combined. */
export function Extras({ refine, onRefine }: Omit<Props, "diet">) {
  return (
    <>
      {EXTRAS.map(({ label }) => {
        const on = refine.extras.includes(label);
        const extras = on ? refine.extras.filter((x) => x !== label) : [...refine.extras, label];
        return (
          <button key={label} onClick={() => onRefine({ ...refine, extras })} aria-pressed={on} className={chip(on)}>
            {label}
          </button>
        );
      })}
    </>
  );
}
