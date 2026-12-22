"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Cart } from "@/lib/types";

export function CartPanel({ token, version, onChange }: { token: string; version: number; onChange: () => void }) {
  const [cart, setCart] = useState<Cart | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api<Cart>("/api/cart", token).then(
      (next) => {
        setCart(next);
        setError("");
      },
      (e) => setError(e.message),
    );
  }, [token]);

  useEffect(load, [load, version]);

  async function setQuantity(dishId: string, quantity: number) {
    setError("");
    try {
      setCart(await api<Cart>(`/api/cart/items/${dishId}`, token, "PATCH", { quantity }));
      onChange();
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <section className="card">
      <h2 className="font-medium">Cart</h2>
      {!cart?.lines.length ? (
        <p className="text-sm text-stone-500">Your cart is empty.</p>
      ) : (
        <>
          <p className="mb-2 text-xs text-stone-500">{cart.restaurant_name}</p>
          <ul className="space-y-2 text-sm">
            {cart.lines.map((line) => (
              <li key={line.dish_id} className="flex items-center justify-between gap-2">
                <span className="flex-1">{line.name}</span>
                <span className="flex items-center gap-1">
                  <button
                    className="btn-quiet px-2 py-0"
                    aria-label={`One less ${line.name}`}
                    onClick={() => void setQuantity(line.dish_id, line.quantity - 1)}
                  >
                    −
                  </button>
                  <span className="w-5 text-center">{line.quantity}</span>
                  <button
                    className="btn-quiet px-2 py-0"
                    aria-label={`One more ${line.name}`}
                    onClick={() => void setQuantity(line.dish_id, line.quantity + 1)}
                  >
                    +
                  </button>
                </span>
                <span className="w-14 text-right">₹{line.line_total}</span>
              </li>
            ))}
          </ul>
          <p className="mt-2 flex justify-between border-t border-stone-200 pt-2 text-sm font-medium">
            <span>Subtotal · about {cart.eta_minutes} min</span>
            <span>₹{cart.subtotal}</span>
          </p>
          {[...cart.problems, ...cart.second_confirmation_reasons].map((note) => (
            <p key={note} className="mt-1 text-xs text-red-700">
              {note}
            </p>
          ))}
        </>
      )}
      {error && (
        <p role="alert" className="mt-1 text-xs text-red-700">
          {error}
        </p>
      )}
    </section>
  );
}
