"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Waking } from "./Waking";
import { api, wake } from "@/lib/api";
import { CITIES } from "@/lib/types";
import { DietFields } from "./DietFields";
import { Plate, Squiggle } from "./Decor";
import { Brand } from "./NavBar";

export function AuthForm({ onToken }: { onToken: (token: string) => void }) {
  const [signup, setSignup] = useState(false);
  const [diet, setDiet] = useState("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(wake, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
    const body = signup
      ? { ...form, diet, allergens, budget: form.budget ? Number(form.budget) : null }
      : { email: form.email, password: form.password };
    setBusy(true);
    setError("");
    try {
      const { token } = await api<{ token: string }>(`/api/auth/${signup ? "signup" : "login"}`, null, "POST", body);
      onToken(token);
    } catch (problem) {
      setError((problem as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-panel p-10 lg:flex">
        <span aria-hidden className="dots absolute top-8 right-8 h-32 w-24 text-leaf/50" />
        <Brand />
        <Plate dish="Veg Thali" className="mx-auto w-full max-w-sm" />
        <div>
          <p className="flex items-center gap-4 text-3xl font-bold uppercase">
            Good food,
            <Squiggle className="w-32" />
          </p>
          <p className="text-3xl font-bold uppercase">just ask.</p>
          <p className="mt-2 text-sm text-sage">Say what you are craving. Genie does the rest.</p>
        </div>
      </aside>
      <main className="mx-auto w-full max-w-sm self-center px-4 py-12">
      <Brand className="lg:hidden" />
      <h1 className="mt-4 text-2xl font-semibold">{signup ? "Create your account" : "Welcome back"}</h1>
      <p className="mb-6 text-sm text-sage">Ask for food. Nothing is ordered until you say yes.</p>
      <form onSubmit={submit} className="card space-y-3">
        {signup && (
          <label className="block">
            <span className="label">Name</span>
            <input name="name" className="field" maxLength={100} />
          </label>
        )}
        <label className="block">
          <span className="label">Email</span>
          <input name="email" type="email" required className="field" autoComplete="email" />
        </label>
        <label className="block">
          <span className="label">Password</span>
          <input
            name="password"
            type="password"
            required
            minLength={signup ? 8 : 1}
            className="field"
            autoComplete={signup ? "new-password" : "current-password"}
          />
        </label>
        {signup && (
          <>
            <DietFields diet={diet} allergens={allergens} onDiet={setDiet} onAllergens={setAllergens} />
            <label className="block">
              <span className="label">City</span>
              <select name="city" className="field">
                {CITIES.map((city) => (
                  <option key={city}>{city}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="label">Usual budget per order, ₹ (optional)</span>
              <input name="budget" type="number" min={1} max={1000000} className="field" />
            </label>
          </>
        )}
        {error && (
          <p role="alert" className="text-sm text-rose-300">
            {error}
          </p>
        )}
        {busy && <Waking />}
        <button className="btn w-full" disabled={busy}>
          {signup ? "Create account" : "Sign in"}
        </button>
      </form>
      <button className="mt-4 text-sm text-leaf underline" onClick={() => (setSignup(!signup), setError(""))}>
        {signup ? "I already have an account" : "Create an account"}
      </button>
      </main>
    </div>
  );
}
