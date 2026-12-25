import type { Cart } from "@/lib/types";
import { DishImage } from "./DishImage";

type Props = {
  cart: Cart | null;
  error: string;
  onQuantity: (dishId: string, quantity: number) => void;
  onCheckout: () => void;
};

export function CartPanel({ cart, error, onQuantity, onCheckout }: Props) {
  return (
    <section className="card">
      <h2 className="heading">Cart</h2>
      {!cart?.lines.length ? (
        <p className="mt-1 text-sm text-stone-500">Your cart is empty.</p>
      ) : (
        <>
          <p className="mb-3 text-xs text-stone-500">{cart.restaurant_name}</p>
          <ul className="space-y-3 text-sm">
            {cart.lines.map((line) => (
              <li key={line.dish_id} className="flex items-center gap-3">
                <DishImage dish={line.name} width={120} height={120} className="size-12 shrink-0 rounded-xl" />
                <div className="min-w-0 flex-1">
                  <p className="leading-snug font-medium">{line.name}</p>
                  <p className="text-xs text-stone-500">₹{line.line_total}</p>
                </div>
                <span className="flex items-center gap-1">
                  <button
                    className="btn-quiet px-2 py-0"
                    aria-label={`One less ${line.name}`}
                    onClick={() => onQuantity(line.dish_id, line.quantity - 1)}
                  >
                    −
                  </button>
                  <span className="w-5 text-center font-semibold">{line.quantity}</span>
                  <button
                    className="btn-quiet px-2 py-0"
                    aria-label={`One more ${line.name}`}
                    onClick={() => onQuantity(line.dish_id, line.quantity + 1)}
                  >
                    +
                  </button>
                </span>
              </li>
            ))}
          </ul>
          <p className="mt-4 flex justify-between border-t border-dashed border-stone-200 pt-3 text-sm font-bold">
            {/* No delivery time for a cart that cannot be delivered. */}
            <span>Subtotal{cart.problems.length ? "" : ` · about ${cart.eta_minutes} min`}</span>
            <span>₹{cart.subtotal}</span>
          </p>
          {[...cart.problems, ...cart.second_confirmation_reasons].map((note) => (
            <p key={note} className="mt-1 text-xs text-red-700">
              {note}
            </p>
          ))}
          {cart.problems.length > 0 && (
            <p className="mt-2 text-xs text-stone-600">Remove these dishes, or change your address or diet, to check out.</p>
          )}
          <button className="btn mt-3 w-full" onClick={onCheckout} disabled={cart.problems.length > 0}>
            Checkout with Genie
          </button>
        </>
      )}
      {error && (
        <p role="alert" className="mt-2 text-xs text-red-700">
          {error}
        </p>
      )}
    </section>
  );
}
