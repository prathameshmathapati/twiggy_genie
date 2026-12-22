"""One cart per user, one restaurant per cart.

Every change bumps `version`, which invalidates confirmations issued for the old contents.
Writers lock the cart row first, so concurrent requests from one user run one at a time.
"""

from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.errors import DomainError, not_found
from app.db.models import Address, Cart, CartItem, Dish, Profile, Restaurant
from app.domain import accounts, geo, guardrails
from app.domain.views import CartLine, CartView


@dataclass
class CartState:
    cart: Cart
    profile: Profile
    address: Address
    restaurant: Restaurant | None
    rows: list[tuple[CartItem, Dish]]

    @property
    def total(self) -> int:
        return sum(dish.price * item.quantity for item, dish in self.rows)

    @property
    def eta_minutes(self) -> int | None:
        """Dishes are cooked in parallel, so the slowest one sets the preparation time."""
        if not self.rows:
            return None
        slowest = max(dish.prep_minutes for _, dish in self.rows)
        return geo.eta_minutes(slowest, self.restaurant, self.address)

    def violations(self) -> list[guardrails.Violation]:
        if not self.rows:
            return []
        found = guardrails.restaurant_violations(self.restaurant, self.address.city)
        for _, dish in self.rows:
            found.extend(guardrails.dish_violations(self.profile.diet, self.profile.allergens, dish))
        return found

    def second_confirmation_reasons(self) -> list[str]:
        threshold = get_settings().high_value_threshold
        budget = self.profile.default_budget
        reasons = []
        if self.total > threshold:
            reasons.append(f"The total ₹{self.total} is above ₹{threshold}.")
        if budget is not None and self.total > budget:
            reasons.append(f"The total ₹{self.total} is above your budget of ₹{budget}.")
        return reasons

    def lines(self) -> list[CartLine]:
        return [
            CartLine(
                dish_id=dish.id,
                name=dish.name,
                unit_price=dish.price,
                quantity=item.quantity,
                line_total=dish.price * item.quantity,
                veg_type=dish.veg_type,
                allergens=dish.allergens,
            )
            for item, dish in self.rows
        ]


def lock(db: Session, user_id: int) -> Cart:
    db.execute(
        insert(Cart).values(user_id=user_id, version=0, updated_at=clock.now()).on_conflict_do_nothing()
    )
    return db.execute(
        select(Cart).where(Cart.user_id == user_id).with_for_update().execution_options(populate_existing=True)
    ).scalar_one()


def state(db: Session, user_id: int, cart: Cart | None = None) -> CartState:
    profile, address = accounts.context(db, user_id)
    cart = cart or db.get(Cart, user_id) or Cart(user_id=user_id, version=0)
    rows = [
        (item, dish)
        for item, dish in db.execute(
            select(CartItem, Dish)
            .join(Dish, Dish.id == CartItem.dish_id)
            .where(CartItem.user_id == user_id)
            .order_by(CartItem.dish_id)
        )
    ]
    # From the dishes, not the cart row: a reader holds no lock, so the row may be older than the items.
    restaurant = db.get(Restaurant, rows[0][1].restaurant_id) if rows else None
    return CartState(cart, profile, address, restaurant, rows)


def view(db: Session, user_id: int) -> CartView:
    current = state(db, user_id)
    return CartView(
        restaurant_id=current.restaurant.id if current.restaurant else None,
        restaurant_name=current.restaurant.name if current.restaurant else None,
        lines=current.lines(),
        item_count=sum(item.quantity for item, _ in current.rows),
        subtotal=current.total,
        eta_minutes=current.eta_minutes,
        default_budget=current.profile.default_budget,
        needs_second_confirmation=bool(current.second_confirmation_reasons()),
        second_confirmation_reasons=current.second_confirmation_reasons(),
        problems=[v.message for v in current.violations()],
    )


def _touch(db: Session, cart: Cart) -> None:
    has_items = db.scalar(select(CartItem.dish_id).where(CartItem.user_id == cart.user_id).limit(1))
    if has_items is None:
        cart.restaurant_id = None
    cart.version += 1
    cart.updated_at = clock.now()
    db.flush()


def _check_quantity(quantity: int, minimum: int) -> None:
    maximum = get_settings().max_quantity_per_dish
    if not minimum <= quantity <= maximum:
        raise DomainError("INVALID_QUANTITY", f"Quantity must be between {minimum} and {maximum}.", status=422)


def _orderable_dish(db: Session, user_id: int, dish_id: str) -> Dish:
    """The dish, only if this user is allowed to order it right now."""
    profile, address = accounts.context(db, user_id)
    dish = db.get(Dish, dish_id)
    if dish is None:
        raise not_found("DISH_NOT_FOUND", f"No dish {dish_id}.")
    restaurant = db.get(Restaurant, dish.restaurant_id)
    guardrails.enforce(
        guardrails.restaurant_violations(restaurant, address.city)
        + guardrails.dish_violations(profile.diet, profile.allergens, dish)
    )
    return dish


def add_item(db: Session, user_id: int, dish_id: str, quantity: int = 1, replace_cart: bool = False) -> CartView:
    """Add `quantity` more of a dish."""
    _check_quantity(quantity, 1)
    cart = lock(db, user_id)
    dish = _orderable_dish(db, user_id, dish_id)
    if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        if not replace_cart:
            raise DomainError(
                "DIFFERENT_RESTAURANT",
                "Your cart has dishes from another restaurant. Set replace_cart to empty it first.",
                status=409,
                details={"cart_restaurant_id": cart.restaurant_id},
            )
        db.execute(delete(CartItem).where(CartItem.user_id == user_id))
    cart.restaurant_id = dish.restaurant_id

    item = db.get(CartItem, (user_id, dish_id), populate_existing=True)
    if item is None:
        db.add(CartItem(user_id=user_id, dish_id=dish_id, quantity=quantity))
    else:
        _check_quantity(item.quantity + quantity, 1)
        item.quantity += quantity
    db.flush()
    _touch(db, cart)
    return view(db, user_id)


def set_quantity(db: Session, user_id: int, dish_id: str, quantity: int) -> CartView:
    """Set a dish that is already in the cart to `quantity`; 0 removes it."""
    _check_quantity(quantity, 0)
    cart = lock(db, user_id)
    item = db.get(CartItem, (user_id, dish_id), populate_existing=True)
    if item is None:
        raise not_found("NOT_IN_CART", f"Dish {dish_id} is not in your cart.")
    if quantity == 0:
        db.delete(item)  # removing is always allowed
    else:
        if quantity > item.quantity:
            _orderable_dish(db, user_id, dish_id)
        item.quantity = quantity
    db.flush()
    _touch(db, cart)
    return view(db, user_id)


def clear(db: Session, user_id: int, cart: Cart | None = None) -> CartView:
    cart = cart or lock(db, user_id)
    db.execute(delete(CartItem).where(CartItem.user_id == user_id))
    _touch(db, cart)
    return view(db, user_id)
