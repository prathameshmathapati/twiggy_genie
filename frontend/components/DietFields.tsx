import { ALLERGENS, DIETS } from "@/lib/types";

type Props = {
  diet: string;
  allergens: string[];
  onDiet: (diet: string) => void;
  onAllergens: (allergens: string[]) => void;
};

export function DietFields({ diet, allergens, onDiet, onAllergens }: Props) {
  return (
    <>
      <label className="block">
        <span className="label">Diet</span>
        <select className="field" value={diet} onChange={(e) => onDiet(e.target.value)}>
          {DIETS.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
      </label>
      <fieldset>
        <legend className="label">Allergies</legend>
        <div className="flex flex-wrap gap-x-4 gap-y-1">
          {ALLERGENS.map((a) => (
            <label key={a} className="flex items-center gap-1.5 text-sm">
              <input
                type="checkbox"
                className="accent-leaf"
                checked={allergens.includes(a)}
                onChange={(e) => onAllergens(e.target.checked ? [...allergens, a] : allergens.filter((x) => x !== a))}
              />
              {a.replace("_", " ")}
            </label>
          ))}
        </div>
      </fieldset>
    </>
  );
}
