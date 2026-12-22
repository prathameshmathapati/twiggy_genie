"use client";

import { useCallback, useEffect, useState } from "react";
import { AuthForm } from "@/components/AuthForm";
import { CartPanel } from "@/components/CartPanel";
import { Chat } from "@/components/Chat";
import { MenuPanel } from "@/components/MenuPanel";
import { OrdersPanel } from "@/components/OrdersPanel";
import { ProfilePanel } from "@/components/ProfilePanel";
import { api } from "@/lib/api";

const KEY = "twiggy-token";

export default function Home() {
  const [token, setToken] = useState<string | null | undefined>(undefined);
  // Bumped whenever something changed on the server, so the panels reload.
  const [version, setVersion] = useState(0);
  const changed = useCallback(() => setVersion((v) => v + 1), []);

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

  useEffect(() => {
    if (token) api("/api/profile", token).catch((e) => e.status === 401 && signOut());
  }, [token, signOut]);

  if (token === undefined) return null;
  if (!token) return <AuthForm onToken={signIn} />;

  async function logOut() {
    await api("/api/auth/logout", token!, "POST").catch(() => undefined);
    signOut();
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-3">
      <header className="mb-3 flex items-center justify-between">
        <h1 className="text-lg font-semibold">Twiggy Genie</h1>
        <button className="btn-quiet" onClick={() => void logOut()}>
          Sign out
        </button>
      </header>
      <div className="grid gap-4 md:grid-cols-[1fr_20rem]">
        <Chat token={token} onChange={changed} onSignedOut={signOut} />
        <aside className="space-y-4">
          <CartPanel token={token} version={version} onChange={changed} />
          <OrdersPanel token={token} version={version} onChange={changed} />
          <MenuPanel token={token} onChange={changed} />
          <ProfilePanel token={token} version={version} onChange={changed} />
        </aside>
      </div>
    </main>
  );
}
