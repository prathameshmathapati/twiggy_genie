"use client";

import { useEffect, useState } from "react";
import { api, events } from "@/lib/api";
import type { Order } from "@/lib/types";
import { DishImage } from "./DishImage";

const FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
const isLive = (order: Order) => order.status !== "DELIVERED" && order.status !== "CANCELLED";

type Props = { token: string; version: number; active: boolean; onChange: () => void };

export function OrdersPanel({ token, version, active, onChange }: Props) {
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
  }, [token, version, active]);

  // Streams only while this page is on screen: a browser allows few open connections per server.
  const live = active ? orders.filter(isLive).slice(0, 2).map((o) => o.order_id).join(",") : "";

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
    <section>
      <h1 className="mb-4 text-2xl font-extrabold">Your orders</h1>
      {!orders.length && <p className="text-sm text-stone-500">No orders yet.</p>}
      {error && (
        <p role="alert" className="mb-2 text-sm text-red-700">
          {error}
        </p>
      )}
      <ul className="grid gap-4 lg:grid-cols-2">
        {orders.slice(0, 10).map((order) => (
          <li key={order.order_id} className="card flex gap-4">
            <DishImage dish={order.lines[0]?.name ?? ""} width={200} height={200} className="size-20 shrink-0 rounded-2xl" />
            <div className="min-w-0 flex-1 text-sm">
              <p className="flex justify-between gap-2 font-bold">
                <span>{order.restaurant_name}</span>
                <span>₹{order.total}</span>
              </p>
              <p className="text-xs text-stone-500">{order.lines.map((l) => `${l.quantity} × ${l.name}`).join(", ")}</p>
              {isLive(order) && (
                <div className="mt-3 flex gap-1" aria-hidden>
                  {FLOW.map((step, i) => (
                    <span
                      key={step}
                      className={`h-1.5 flex-1 rounded-full ${i <= FLOW.indexOf(order.status) ? "bg-green-600" : "bg-stone-200"}`}
                    />
                  ))}
                </div>
              )}
              <p className="mt-2 flex items-center justify-between text-xs">
                <span
                  className={`rounded-full px-2.5 py-1 font-semibold capitalize ${
                    order.status === "CANCELLED" ? "bg-red-50 text-red-700" : "bg-green-50 text-green-800"
                  }`}
                >
                  {order.status.replaceAll("_", " ").toLowerCase()}
                </span>
                {order.can_cancel && (
                  <button className="text-red-700 underline" onClick={() => void cancel(order.order_id)}>
                    Cancel order
                  </button>
                )}
              </p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
