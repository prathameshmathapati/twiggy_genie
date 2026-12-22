"""Preview and place.

An order is created only here, only from an unused, unexpired confirmation that belongs
to the caller and still describes the cart exactly. Orders that are large or over budget
need two such steps.
"""

import hashlib
import json
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import clock, security
from app.core.config import get_settings
from app.core.errors import DomainError
from app.db.models import OrderConfirmation
from app.domain import cart, guardrails, orders
from app.domain.views import AddressView, PlaceResult, PreviewView


def _snapshot_hash(current: cart.CartState) -> str:
    """Fingerprint of everything the user saw: items, prices and destination."""
    payload = [
        [dish.id, item.quantity, dish.price] for item, dish in current.rows
    ] + [current.address.id, current.address.lat, current.address.lng]
    return hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def _checked_state(db: Session, user_id: int, locked_cart, max_total: int | None) -> cart.CartState:
    current = cart.state(db, user_id, locked_cart)
    if not current.rows:
        raise DomainError("CART_EMPTY", "Your cart is empty.", status=409)
    guardrails.enforce(current.violations())
    if max_total is not None and current.total > max_total:
        raise DomainError(
            "OVER_MAX_TOTAL",
            f"The total ₹{current.total} is above the limit of ₹{max_total} given for this order.",
            status=409,
            details={"total": current.total, "max_total": max_total},
        )
    return current


def _revoke_outstanding(db: Session, user_id: int) -> None:
    db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.user_id == user_id,
            OrderConfirmation.used_at.is_(None),
            OrderConfirmation.revoked_at.is_(None),
        )
        .values(revoked_at=clock.now())
    )


def _issue(db: Session, current: cart.CartState, max_total: int | None, stage: int) -> OrderConfirmation:
    """Create a confirmation and retire every earlier unused one: only the latest preview counts."""
    now = clock.now()
    _revoke_outstanding(db, current.cart.user_id)
    confirmation = OrderConfirmation(
        id=security.new_id("cnf", 24),
        user_id=current.cart.user_id,
        cart_version=current.cart.version,
        snapshot_hash=_snapshot_hash(current),
        total=current.total,
        max_total=max_total,
        stage=stage,
        created_at=now,
        expires_at=now + timedelta(seconds=get_settings().confirmation_ttl_seconds),
    )
    db.add(confirmation)
    db.flush()
    return confirmation


def preview(db: Session, user_id: int, max_total: int | None = None) -> PreviewView:
    locked = cart.lock(db, user_id)
    try:
        current = _checked_state(db, user_id, locked, max_total)
    except DomainError as error:
        if error.code == "OVER_MAX_TOTAL":
            # The user just set a limit: an earlier preview must not get round it.
            _revoke_outstanding(db, user_id)
            error.keep_changes = True
        raise
    confirmation = _issue(db, current, max_total, stage=1)
    reasons = current.second_confirmation_reasons()
    return PreviewView(
        confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
        restaurant_id=current.restaurant.id,
        restaurant_name=current.restaurant.name,
        lines=current.lines(),
        total=current.total,
        eta_minutes=current.eta_minutes,
        delivery_address=AddressView.model_validate(current.address, from_attributes=True),
        needs_second_confirmation=bool(reasons),
        second_confirmation_reasons=reasons,
    )


def place(db: Session, user_id: int, confirmation_id: str) -> PlaceResult:
    locked = cart.lock(db, user_id)  # same lock order as every other writer
    confirmation = db.execute(
        select(OrderConfirmation)
        .where(OrderConfirmation.id == confirmation_id, OrderConfirmation.user_id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()

    def refuse(code: str, message: str) -> DomainError:
        return DomainError(code, message, status=409)

    if confirmation is None:  # also covers another user's ID, without saying so
        raise refuse("CONFIRMATION_INVALID", "Unknown confirmation ID. Call preview_order first.")
    if confirmation.used_at is not None:
        raise refuse("CONFIRMATION_USED", "This confirmation was already used. Call preview_order again.")
    if confirmation.revoked_at is not None:
        raise refuse("CONFIRMATION_STALE", "A newer preview replaced this one.")
    if confirmation.expires_at <= clock.now():
        raise refuse("CONFIRMATION_EXPIRED", "This confirmation expired. Call preview_order again.")
    if locked.version != confirmation.cart_version:
        raise refuse("CONFIRMATION_STALE", "The cart changed after the preview. Call preview_order again.")

    current = _checked_state(db, user_id, locked, confirmation.max_total)
    if _snapshot_hash(current) != confirmation.snapshot_hash:
        raise refuse("CONFIRMATION_STALE", "Prices or the address changed. Call preview_order again.")

    confirmation.used_at = clock.now()
    # Recomputed now, not trusted from the preview: the budget may have changed since.
    reasons = current.second_confirmation_reasons()
    if reasons and confirmation.stage < 2:
        second = _issue(db, current, confirmation.max_total, stage=2)
        return PlaceResult(
            status="needs_reconfirmation",
            message=" ".join(reasons)
            + " Nothing has been ordered. Ask the user to confirm again, then call place_order with the new ID.",
            confirmation_id=second.id,
            total=current.total,
            expires_at=second.expires_at,
        )

    order = orders.create(db, user_id, current, confirmation.id)
    cart.clear(db, user_id, locked)
    return PlaceResult(
        status="placed",
        message=f"Order {order.order_id} placed.",
        order=order,
        total=order.total,
    )
