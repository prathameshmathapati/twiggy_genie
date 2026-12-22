"use client";

import { useEffect, useState } from "react";
import { api, events } from "@/lib/api";
import type { Order } from "@/lib/types";

const FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
const isLive = (order: Order) => order.status !== "DELIVERED" && order.status !== "CANCELLED";

export function OrdersPanel({ token, version, onChange }: { token: string; version: number; onChange: () => void }) {
  const [orders, setOrders] = useState<Order[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Order[]>("/api/orders", token).then(
      (next) => {
        setOrders(next);
        setError("");
      },
      (e) => setError(e.message),
    );
  }, [token, version]);

  const live = orders.filter(isLive).map((o) => o.order_id).join(",");

  useEffect(() => {
    if (!live) return;
    const stop = new AbortController();
    for (const id of live.split(",")) {
      void (async () => {
        try {
          const path = `/api/orders/${id}/events`;
          for await (const next of events<Order>(path, token, { signal: stop.signal })) {
            setOrders((all) => all.map((o) => (o.order_id === next.order_id ? next : o)));
          }
        } catch (problem) {
          if (!stop.signal.aborted) setError((problem as Error).message);
        }
      })();
    }
    return () => stop.abort();
  }, [live, token]);

  async function cancel(id: string) {
    setError("");
    try {
      await api(`/api/orders/${id}/cancel`, token, "POST");
    } catch (problem) {
      setError((problem as Error).message);
    }
    onChange();
  }

  return (
    <section className="card">
      <h2 className="mb-1 font-medium">Orders</h2>
      {!orders.length && <p className="text-sm text-stone-500">No orders yet.</p>}
      <ul className="space-y-3 text-sm">
        {orders.slice(0, 5).map((order) => (
          <li key={order.order_id}>
            <p className="flex justify-between font-medium">
              <span>{order.restaurant_name}</span>
              <span>₹{order.total}</span>
            </p>
            <p className="text-xs text-stone-500">
              {order.lines.map((l) => `${l.quantity} × ${l.name}`).join(", ")}
            </p>
            {isLive(order) && (
              <div className="my-1 flex gap-1" aria-hidden>
                {FLOW.map((step, i) => (
                  <span
                    key={step}
                    className={`h-1 flex-1 rounded ${i <= FLOW.indexOf(order.status) ? "bg-green-600" : "bg-stone-200"}`}
                  />
                ))}
              </div>
            )}
            <p className="flex items-center justify-between text-xs">
              <span>{order.status.replaceAll("_", " ").toLowerCase()}</span>
              {order.can_cancel && (
                <button className="text-red-700 underline" onClick={() => void cancel(order.order_id)}>
                  Cancel
                </button>
              )}
            </p>
          </li>
        ))}
      </ul>
      {error && (
        <p role="alert" className="mt-1 text-xs text-red-700">
          {error}
        </p>
      )}
    </section>
  );
}
