"use client";

import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { CITIES, type Profile } from "@/lib/types";
import { DietFields } from "./DietFields";

type Note = { id: number; note: string };

export function ProfilePanel({ token, version, onChange }: { token: string; version: number; onChange: () => void }) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [notes, setNotes] = useState<Note[]>([]);
  const [status, setStatus] = useState("");

  useEffect(() => {
    api<Profile>("/api/profile", token).then(setProfile, (e) => setStatus(e.message));
    api<Note[]>("/api/preferences", token).then(setNotes, (e) => setStatus(e.message));
  }, [token, version]);

  if (!profile) return <section className="card text-sm text-stone-500">{status || "Loading profile…"}</section>;

  const change = (part: Partial<Profile>) => {
    setProfile({ ...profile, ...part });
    setStatus("");
  };

  async function save(event: FormEvent) {
    event.preventDefault();
    const { diet, allergens, default_budget } = profile!;
    try {
      await api("/api/profile", token, "PATCH", { diet, allergens, default_budget });
      setStatus("Saved. It applies to your next chat.");
      onChange();
    } catch (problem) {
      setStatus((problem as Error).message);
    }
  }

  async function moveTo(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const { city, line1 } = Object.fromEntries(new FormData(form)) as Record<string, string>;
    try {
      await api("/api/addresses", token, "POST", { city, line1, make_default: true });
      form.reset();
      setStatus(`Delivering to ${line1}, ${city} from now on.`);
      onChange();
    } catch (problem) {
      setStatus((problem as Error).message);
    }
  }

  async function forget(id: number) {
    await api(`/api/preferences/${id}`, token, "DELETE").catch((e) => setStatus(e.message));
    setNotes((all) => all.filter((n) => n.id !== id));
  }

  return (
    <details className="card">
      <summary className="cursor-pointer font-medium">
        Profile
        <span className="ml-2 text-xs font-normal text-stone-500">
          {profile.city} · {profile.diet}
          {profile.allergens.length ? ` · no ${profile.allergens.join(", ")}` : ""}
        </span>
      </summary>
      <form onSubmit={save} className="mt-3 space-y-3">
        <DietFields
          diet={profile.diet}
          allergens={profile.allergens}
          onDiet={(diet) => change({ diet })}
          onAllergens={(allergens) => change({ allergens })}
        />
        <label className="block">
          <span className="label">Usual budget per order, ₹</span>
          <input
            type="number"
            min={1}
            max={1000000}
            className="field"
            value={profile.default_budget ?? ""}
            onChange={(e) => change({ default_budget: e.target.value ? Number(e.target.value) : null })}
          />
        </label>
        <button className="btn">Save</button>
        {status && <p className="text-xs text-stone-600">{status}</p>}
      </form>
      <form onSubmit={moveTo} className="mt-3 space-y-2 border-t border-stone-200 pt-3">
        <p className="label">New delivery address</p>
        <input name="line1" required maxLength={200} className="field" placeholder="Flat, street" aria-label="Address" />
        <select key={profile.city} name="city" className="field" defaultValue={profile.city} aria-label="City">
          {CITIES.map((city) => (
            <option key={city}>{city}</option>
          ))}
        </select>
        <button className="btn-quiet">Deliver here</button>
      </form>
      {notes.length > 0 && (
        <div className="mt-3">
          <p className="label">Genie remembers</p>
          <ul className="space-y-1 text-sm">
            {notes.map((n) => (
              <li key={n.id} className="flex justify-between gap-2">
                <span>{n.note}</span>
                <button className="text-xs text-red-700 underline" onClick={() => void forget(n.id)}>
                  Forget
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </details>
  );
}
