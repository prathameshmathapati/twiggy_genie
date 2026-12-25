"use client";

import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { CITIES, type Address, type Profile } from "@/lib/types";
import { DietFields } from "./DietFields";

type Note = { id: number; note: string };

export function ProfilePanel({ token, version, onChange }: { token: string; version: number; onChange: () => void }) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [notes, setNotes] = useState<Note[]>([]);
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [moved, setMoved] = useState("");
  const [status, setStatus] = useState("");

  useEffect(() => {
    api<Profile>("/api/profile", token).then(setProfile, (e) => setStatus(e.message));
    api<Note[]>("/api/preferences", token).then(setNotes, (e) => setStatus(e.message));
    api<Address[]>("/api/addresses", token).then(setAddresses, (e) => setMoved(e.message));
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
      setMoved(`Delivering to ${line1}, ${city} from now on.`);
      onChange();
    } catch (problem) {
      setMoved((problem as Error).message);
    }
  }

  async function deliverTo(address: Address) {
    try {
      await api(`/api/addresses/${address.id}/default`, token, "POST");
      setMoved(`Delivering to ${address.line1}, ${address.city} from now on.`);
      onChange();
    } catch (problem) {
      setMoved((problem as Error).message);
    }
  }

  async function forget(id: number) {
    await api(`/api/preferences/${id}`, token, "DELETE").catch((e) => setStatus(e.message));
    setNotes((all) => all.filter((n) => n.id !== id));
  }

  return (
    <section className="card max-w-xl">
      <h1 className="text-2xl font-extrabold">Your profile</h1>
      <p className="text-sm text-stone-500">
        {profile.city} · {profile.diet}
        {profile.allergens.length ? ` · no ${profile.allergens.join(", ")}` : ""}
      </p>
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
      <div className="mt-3 border-t border-stone-200 pt-3">
        <p className="label">Delivery addresses</p>
        <ul className="space-y-1.5 text-sm">
          {addresses.map((address) => (
            <li key={address.id} className="flex items-center justify-between gap-2">
              <span>
                {address.line1}, {address.city}
              </span>
              {address.is_default ? (
                <span className="rounded-full bg-green-50 px-2.5 py-1 text-xs font-semibold text-green-800">
                  Delivering here
                </span>
              ) : (
                <button className="btn-quiet" onClick={() => void deliverTo(address)}>
                  Deliver here
                </button>
              )}
            </li>
          ))}
        </ul>
        {moved && (
          <p role="status" className="mt-1 text-xs text-stone-600">
            {moved}
          </p>
        )}
      </div>
      <form onSubmit={moveTo} className="mt-3 space-y-2">
        <p className="label">New delivery address</p>
        <input name="line1" required maxLength={200} className="field" placeholder="Flat, street" aria-label="Address" />
        <select key={profile.city} name="city" className="field" defaultValue={profile.city} aria-label="City">
          {CITIES.map((city) => (
            <option key={city}>{city}</option>
          ))}
        </select>
        <button className="btn-quiet">Add and deliver here</button>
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
    </section>
  );
}
