import type { View } from "@/lib/types";
import { Icon, type IconName } from "./Icons";

const ITEMS: { view: View; label: string; icon: IconName }[] = [
  { view: "home", label: "Home", icon: "home" },
  { view: "explore", label: "Explore", icon: "explore" },
  { view: "chat", label: "Genie", icon: "chat" },
  { view: "orders", label: "Orders", icon: "orders" },
  { view: "profile", label: "Profile", icon: "profile" },
];

type Props = { view: View; onView: (view: View) => void };

export function Brand({ className = "" }: { className?: string }) {
  return (
    <p className={`text-2xl font-semibold tracking-tight whitespace-nowrap text-leaf ${className}`}>
      twiggy<span className="text-cream"> genie</span>
      <span className="text-gold">.</span>
    </p>
  );
}

/** The links in the top bar on wide screens. */
export function NavLinks({ view, onView }: Props) {
  return (
    <nav className="hidden items-center gap-1 lg:flex">
      {ITEMS.map((item) => (
        <button
          key={item.view}
          onClick={() => onView(item.view)}
          aria-current={view === item.view ? "page" : undefined}
          className={`rounded-full px-3.5 py-1.5 text-sm transition ${
            view === item.view ? "bg-leaf/15 font-semibold text-leaf" : "text-sage hover:text-cream"
          }`}
        >
          {item.label}
        </button>
      ))}
    </nav>
  );
}

/** The same links as a tab bar at the bottom on phones. */
export function TabBar({ view, onView }: Props) {
  return (
    <nav className="fixed inset-x-0 bottom-0 z-20 flex border-t border-edge bg-panel lg:hidden">
      {ITEMS.map((item) => (
        <button
          key={item.view}
          onClick={() => onView(item.view)}
          aria-current={view === item.view ? "page" : undefined}
          className={`flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] ${
            view === item.view ? "text-leaf" : "text-sage"
          }`}
        >
          <Icon name={item.icon} />
          {item.label}
        </button>
      ))}
    </nav>
  );
}
