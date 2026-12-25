"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AuthForm } from "@/components/AuthForm";
import { CartPanel } from "@/components/CartPanel";
import { Chat, type Draft } from "@/components/Chat";
import { ExploreView } from "@/components/ExploreView";
import { HomeView } from "@/components/HomeView";
import { Icon } from "@/components/Icons";
import { OrdersPanel } from "@/components/OrdersPanel";
import { ProfilePanel } from "@/components/ProfilePanel";
import { Brand, Sidebar } from "@/components/Sidebar";
import { api, ApiError } from "@/lib/api";
import { EXTRAS, foodTypes, NO_REFINE, type Filter, type Refine } from "@/lib/filters";
import type { Cart, Dish, Profile, Restaurant, View } from "@/lib/types";

const KEY = "twiggy-token";

export default function Page() {
  const [token, setToken] = useState<string | null | undefined>(undefined);

  useEffect(() => {
    setToken(localStorage.getItem(KEY));
  }, []);

  const signIn = (next: string) => {
    localStorage.setItem(KEY, next);
    setToken(next);
  };
  const signOut = useCallback(() => {
    localStorage.removeItem(KEY);
    setToken(null);
  }, []);

  if (token === undefined) return null;
  if (!token) return <AuthForm onToken={signIn} />;
  return <App token={token} onSignedOut={signOut} />;
}

type Toast = { text: string; action?: { label: string; run: () => void } };

function App({ token, onSignedOut }: { token: string; onSignedOut: () => void }) {
  const [view, setView] = useState<View>("home");
  // Bumped whenever something changed on the server, so the pages reload.
  const [version, setVersion] = useState(0);
  const changed = useCallback(() => setVersion((v) => v + 1), []);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [cart, setCart] = useState<Cart | null>(null);
  const [cartError, setCartError] = useState("");
  const [cartOpen, setCartOpen] = useState(false);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [filter, setFilter] = useState<Filter | null>(null);
  const [chosen, setRefine] = useState<Refine>(NO_REFINE);
  // A food type the diet no longer allows must not keep filtering, with no button left to undo it.
  const allowed = foodTypes(profile?.diet).some((type) => type.value === chosen.vegType);
  const refine = allowed ? chosen : { ...chosen, vegType: "" as const };
  const [restaurantId, setRestaurantId] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [toast, setToast] = useState<Toast | null>(null);

  useEffect(() => {
    api<Profile>("/api/profile", token).then(setProfile, (e) => e.status === 401 && onSignedOut());
    api<Cart>("/api/cart", token).then(
      (next) => (setCart(next), setCartError("")),
      (e) => setCartError(e.message),
    );
  }, [token, version, onSignedOut]);

  useEffect(() => {
    if (!toast || toast.action) return;
    const timer = setTimeout(() => setToast(null), 3000);
    return () => clearTimeout(timer);
  }, [toast]);

  function go(next: View) {
    setView(next);
    setCartOpen(false);
    if (next === "explore") {
      setRestaurantId(null);
      setFilter(null);
      setRefine((current) => ({ ...current, extras: [] }));
    }
    window.scrollTo(0, 0);
  }

  function chat(text: string, send: boolean) {
    setDraft({ id: Date.now(), text, send });
    go("chat");
  }

  async function add(dish: Dish, replace = false) {
    try {
      setCart(await api<Cart>("/api/cart/items", token, "POST", { dish_id: dish.dish_id, replace_cart: replace }));
      setCartError("");
      setToast({ text: `Added ${dish.name} to your cart.` });
      changed();
    } catch (problem) {
      const elsewhere = problem instanceof ApiError && problem.code === "DIFFERENT_RESTAURANT";
      setToast(
        elsewhere
          ? {
              text: "Your cart has dishes from another restaurant.",
              action: { label: "Start a new cart", run: () => void add(dish, true) },
            }
          : { text: (problem as Error).message },
      );
    }
  }

  async function setQuantity(dishId: string, quantity: number) {
    try {
      setCart(await api<Cart>(`/api/cart/items/${dishId}`, token, "PATCH", { quantity }));
      setCartError("");
      changed();
    } catch (problem) {
      setCartError((problem as Error).message);
    }
  }

  const orderInChat = (dish: Dish, restaurant: Restaurant) =>
    chat(`I'd like to order ${dish.name} (${dish.dish_id}) from ${restaurant.name}.`, false);

  async function logOut() {
    await api("/api/auth/logout", token, "POST").catch(() => undefined);
    onSignedOut();
  }

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    const query = search.trim();
    go("explore");
    if (query) setFilter({ label: `“${query}”`, photo: "", params: { query } });
  }

  const count = cart?.lines.reduce((sum, line) => sum + line.quantity, 0) ?? 0;
  const cartPanel = (
    <CartPanel
      cart={cart}
      error={cartError}
      onQuantity={(id, quantity) => void setQuantity(id, quantity)}
      onCheckout={() => chat("Show me a preview of what is in my cart so I can order it.", true)}
    />
  );
  const actions = { onAdd: (dish: Dish) => void add(dish), onChat: orderInChat };

  return (
    <div className="pb-20 lg:pb-0 lg:pl-60">
      <Sidebar view={view} onView={go} onSignOut={() => void logOut()} />

      <header className="sticky top-0 z-10 flex flex-wrap items-center gap-2 bg-[#faf8f6]/90 sm:gap-3 px-4 py-3 backdrop-blur sm:px-8">
        <Brand className="max-sm:text-lg lg:hidden" />
        <button
          className="flex items-center gap-1.5 text-sm font-semibold"
          onClick={() => go("profile")}
          title="Change your delivery address"
        >
          <Icon name="pin" className="size-4 text-orange-600" />
          {profile?.city}
        </button>
        {profile && (
          <span className="hidden rounded-full bg-green-50 px-3 py-1 text-xs font-semibold text-green-800 md:inline">
            {profile.diet}
            {profile.allergens.map((a) => ` · no ${a.replace("_", " ")}`)}
          </span>
        )}
        <form onSubmit={submitSearch} className="order-last w-full sm:order-none sm:ml-auto sm:w-72">
          <label className="relative block">
            <Icon name="search" className="absolute top-3 left-3 size-4 text-stone-400" />
            <input
              className="field pl-9"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              maxLength={100}
              placeholder="Search dishes or restaurants"
              aria-label="Search dishes or restaurants"
            />
          </label>
        </form>
        <button
          className="relative ml-auto grid size-11 place-items-center rounded-full bg-orange-600 text-white shadow-lg shadow-orange-200 sm:ml-0"
          onClick={() => setCartOpen(true)}
          aria-label={`Cart, ${count} items`}
        >
          <Icon name="cart" />
          {count > 0 && (
            <span className="absolute -top-1 -right-1 grid min-w-5 place-items-center rounded-full bg-neutral-950 px-1 text-xs font-bold">
              {count}
            </span>
          )}
        </button>
        <button className="btn-quiet lg:hidden" onClick={() => void logOut()} aria-label="Sign out">
          <Icon name="logout" className="size-4" />
        </button>
      </header>

      <main className="px-4 pb-8 sm:px-8">
        {view === "home" && (
          <HomeView
            token={token}
            version={version}
            diet={profile?.diet}
            refine={refine}
            onRefine={setRefine}
            onAsk={(text) => chat(text, true)}
            onBrowse={(next) => {
              go("explore");
              if (EXTRAS.some((extra) => extra.label === next.label)) {
                setRefine((current) => ({ ...current, extras: [next.label] }));
              } else setFilter(next);
            }}
            onOpen={(id) => {
              go("explore");
              setRestaurantId(id);
            }}
            {...actions}
          />
        )}
        {view === "explore" && (
          <ExploreView
            token={token}
            version={version}
            diet={profile?.diet}
            refine={refine}
            onRefine={setRefine}
            filter={filter}
            restaurantId={restaurantId}
            onFilter={setFilter}
            onOpen={(id) => {
              setRestaurantId(id);
              window.scrollTo(0, 0);
            }}
            {...actions}
          />
        )}
        {/* Chat and orders stay mounted, so a conversation survives a visit to another page. */}
        <div hidden={view !== "chat"} className="grid gap-4 xl:grid-cols-[1fr_22rem]">
          <Chat
            token={token}
            visible={view === "chat"}
            draft={draft}
            onChange={changed}
            onSignedOut={onSignedOut}
          />
          <aside>{cartPanel}</aside>
        </div>
        <div hidden={view !== "orders"}>
          <OrdersPanel token={token} version={version} active={view === "orders"} onChange={changed} />
        </div>
        {view === "profile" && <ProfilePanel token={token} version={version} onChange={changed} />}
        {(view === "home" || view === "explore") && (
          <p className="mt-8 text-center text-xs text-stone-400">
            Food photos are illustrative, from Unsplash. The plate you receive may look different.
          </p>
        )}
      </main>

      {cartOpen && (
        <div className="fixed inset-0 z-30 flex justify-end bg-black/40" onClick={() => setCartOpen(false)}>
          <div className="h-full w-full max-w-sm overflow-y-auto bg-[#faf8f6] p-4" onClick={(e) => e.stopPropagation()}>
            <button className="btn-quiet mb-3 flex items-center gap-1" onClick={() => setCartOpen(false)}>
              <Icon name="close" className="size-4" />
              Close
            </button>
            {cartPanel}
          </div>
        </div>
      )}

      {toast && (
        <div
          role="status"
          className="fixed inset-x-4 bottom-20 z-40 mx-auto flex w-fit max-w-lg items-center gap-3 rounded-2xl bg-neutral-950 px-4 py-3 text-sm text-white shadow-xl lg:bottom-6"
        >
          {toast.text}
          {toast.action && (
            <>
              <button
                className="font-bold text-orange-400"
                onClick={() => {
                  const { run } = toast.action!;
                  setToast(null);
                  run();
                }}
              >
                {toast.action.label}
              </button>
              <button aria-label="Dismiss" onClick={() => setToast(null)}>
                <Icon name="close" className="size-4" />
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
