"""Order lifecycle and the status simulator.

The simulator moves an order along by elapsed time whenever it is read, so it needs no
background worker and survives a host that sleeps.
"""

from datetime import timedelta
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock, security
from app.core.config import get_settings
from app.core.errors import DomainError, not_found
from app.db.models import Order, OrderItem, OrderStatusHistory, Restaurant
from app.domain.views import OrderLine, OrderView, StatusEvent

if TYPE_CHECKING:
    from app.domain.cart import CartState

FLOW = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")
CANCELLABLE = ("PLACED", "ACCEPTED")
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "PLACED": ("ACCEPTED", "CANCELLED"),
    "ACCEPTED": ("PREPARING", "CANCELLED"),
    "PREPARING": ("OUT_FOR_DELIVERY",),
    "OUT_FOR_DELIVERY": ("DELIVERED",),
    "DELIVERED": (),
    "CANCELLED": (),
}


def transition(db: Session, order: Order, status: str, at) -> None:
    if status not in TRANSITIONS[order.status]:
        raise DomainError("INVALID_TRANSITION", f"An order cannot go from {order.status} to {status}.", status=409)
    order.status = status
    db.add(OrderStatusHistory(order_id=order.id, status=status, at=at))
    db.flush()


def sync(db: Session, order: Order) -> None:
    """Apply every step that is due. The caller must hold the order's row lock."""
    settings = get_settings()
    delays = (
        settings.accepted_after_seconds,
        settings.preparing_after_seconds,
        settings.out_for_delivery_after_seconds,
        settings.delivered_after_seconds,
    )
    now = clock.now()
    for status, delay in zip(FLOW[1:], delays):
        due = order.placed_at + timedelta(seconds=delay)
        if due > now:
            break
        if status in TRANSITIONS[order.status]:
            transition(db, order, status, due)


def create(db: Session, user_id: int, current: "CartState", confirmation_id: str) -> OrderView:
    """Only `confirmations.place` calls this."""
    now = clock.now()
    address = current.address
    order = Order(
        id=security.new_id("ord"),
        user_id=user_id,
        restaurant_id=current.restaurant.id,
        confirmation_id=confirmation_id,
        status="PLACED",
        total=current.total,
        eta_minutes=current.eta_minutes,
        delivery_address={
            "label": address.label, "line1": address.line1, "city": address.city,
            "lat": address.lat, "lng": address.lng,
        },
        placed_at=now,
    )
    db.add(order)
    db.flush()
    db.add_all(
        OrderItem(order_id=order.id, dish_id=dish.id, name=dish.name, unit_price=dish.price, quantity=item.quantity)
        for item, dish in current.rows
    )
    db.add(OrderStatusHistory(order_id=order.id, status="PLACED", at=now))
    db.flush()
    return _view(db, order)


def _view(db: Session, order: Order) -> OrderView:
    items = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.dish_id))
    history = db.scalars(select(OrderStatusHistory).where(OrderStatusHistory.order_id == order.id))
    rank = {status: index for index, status in enumerate((*FLOW, "CANCELLED"))}
    return OrderView(
        order_id=order.id,
        restaurant_id=order.restaurant_id,
        restaurant_name=db.get(Restaurant, order.restaurant_id).name,
        status=order.status,
        lines=[OrderLine.model_validate(i, from_attributes=True) for i in items],
        total=order.total,
        eta_minutes=order.eta_minutes,
        placed_at=order.placed_at,
        history=[StatusEvent(status=h.status, at=h.at) for h in sorted(history, key=lambda h: rank[h.status])],
        can_cancel=order.status in CANCELLABLE,
        delivery_city=order.delivery_address["city"],
    )


def _locked_order(db: Session, user_id: int, order_id: str) -> Order:
    order = db.execute(
        select(Order)
        .where(Order.id == order_id, Order.user_id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if order is None:  # also covers another user's order, without saying so
        raise not_found("ORDER_NOT_FOUND", f"No order {order_id}.")
    sync(db, order)
    return order


def track(db: Session, user_id: int, order_id: str) -> OrderView:
    return _view(db, _locked_order(db, user_id, order_id))


def history(db: Session, user_id: int, limit: int = 20) -> list[OrderView]:
    ids = db.scalars(
        select(Order.id).where(Order.user_id == user_id).order_by(Order.placed_at.desc()).limit(limit)
    ).all()
    return [track(db, user_id, order_id) for order_id in ids]


def cancel(db: Session, user_id: int, order_id: str) -> OrderView:
    order = _locked_order(db, user_id, order_id)
    if order.status not in CANCELLABLE:
        raise DomainError(
            "CANNOT_CANCEL", f"The order is {order.status} and can no longer be cancelled.", status=409
        )
    transition(db, order, "CANCELLED", clock.now())
    return _view(db, order)
