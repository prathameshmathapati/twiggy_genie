import type { View } from "@/lib/types";
import { Icon, type IconName } from "./Icons";

const ITEMS: { view: View; label: string; icon: IconName }[] = [
  { view: "home", label: "Home", icon: "home" },
  { view: "explore", label: "Explore", icon: "explore" },
  { view: "chat", label: "Chat with Genie", icon: "chat" },
  { view: "orders", label: "Orders", icon: "orders" },
  { view: "profile", label: "Profile", icon: "profile" },
];

type Props = { view: View; onView: (view: View) => void; onSignOut: () => void };

export function Brand({ className = "" }: { className?: string }) {
  return (
    <p className={`text-2xl font-extrabold tracking-tight ${className}`}>
      <span className="text-orange-500">twiggy</span> genie
    </p>
  );
}

/** A dark side bar on wide screens, a tab bar at the bottom on phones. */
export function Sidebar({ view, onView, onSignOut }: Props) {
  return (
    <>
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-60 flex-col bg-neutral-950 px-4 py-6 text-neutral-300 lg:flex">
        <Brand className="px-3 text-white" />
        <nav className="mt-8 space-y-1.5">
          {ITEMS.map((item) => (
            <button
              key={item.view}
              onClick={() => onView(item.view)}
              aria-current={view === item.view ? "page" : undefined}
              className={`flex w-full items-center gap-3 rounded-xl px-4 py-3 text-sm font-medium transition ${
                view === item.view
                  ? "bg-orange-600 text-white shadow-lg shadow-orange-900/40"
                  : "hover:bg-white/10 hover:text-white"
              }`}
            >
              <Icon name={item.icon} />
              {item.label}
            </button>
          ))}
        </nav>
        <div className="mt-auto rounded-2xl bg-white/10 p-4">
          <p className="text-sm font-semibold text-white">Not sure what to eat?</p>
          <p className="mt-1 text-xs text-neutral-400">Tell Genie your mood, budget and time.</p>
          <button className="btn mt-3 w-full" onClick={() => onView("chat")}>
            Ask Genie
          </button>
        </div>
        <button className="mt-3 flex items-center gap-3 px-4 py-2 text-sm hover:text-white" onClick={onSignOut}>
          <Icon name="logout" />
          Sign out
        </button>
      </aside>
      <nav className="fixed inset-x-0 bottom-0 z-20 flex border-t border-stone-200 bg-white lg:hidden">
        {ITEMS.map((item) => (
          <button
            key={item.view}
            onClick={() => onView(item.view)}
            aria-current={view === item.view ? "page" : undefined}
            className={`flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] ${
              view === item.view ? "text-orange-600" : "text-stone-500"
            }`}
          >
            <Icon name={item.icon} />
            {item.label.replace(" with Genie", "")}
          </button>
        ))}
      </nav>
    </>
  );
}
