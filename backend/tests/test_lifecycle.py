from datetime import datetime

import pytest

from app.core import clock
from app.core.errors import DomainError
from app.db.base import unit_of_work
from app.db.models import Order
from app.domain import orders
from tests.conftest import error_code

FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def _track(user, order_id):
    return user.get(f"/api/orders/{order_id}").json()


def test_order_moves_through_every_status(make_user):
    user = make_user()
    order_id = user.order()["order_id"]
    for seconds, status in zip((0, 30, 30, 120, 180), FLOW):
        clock.advance(seconds)
        assert _track(user, order_id)["status"] == status
    history = _track(user, order_id)["history"]
    assert [h["status"] for h in history] == FLOW
    times = [datetime.fromisoformat(h["at"]) for h in history]
    assert times == sorted(times)


def test_a_late_read_records_every_step(make_user):
    user = make_user()
    order_id = user.order()["order_id"]
    clock.advance(10_000)
    assert [h["status"] for h in _track(user, order_id)["history"]] == FLOW


@pytest.mark.parametrize("waited", [0, 30])
def test_cancel_before_preparation(make_user, waited):
    user = make_user()
    order_id = user.order()["order_id"]
    clock.advance(waited)
    assert user.post(f"/api/orders/{order_id}/cancel").json()["status"] == "CANCELLED"
    clock.advance(10_000)
    assert _track(user, order_id)["status"] == "CANCELLED"
    assert error_code(user.post(f"/api/orders/{order_id}/cancel")) == "CANNOT_CANCEL"


@pytest.mark.parametrize("waited", [60, 180, 360])
def test_cannot_cancel_once_cooking(make_user, waited):
    user = make_user()
    order_id = user.order()["order_id"]
    clock.advance(waited)
    response = user.post(f"/api/orders/{order_id}/cancel")
    assert (response.status_code, error_code(response)) == (409, "CANNOT_CANCEL")


def test_invalid_transitions_are_rejected(make_user):
    order_id = make_user().order()["order_id"]
    with unit_of_work() as db:
        order = db.get(Order, order_id)
        for status in ("PREPARING", "DELIVERED", "PLACED"):
            with pytest.raises(DomainError):
                orders.transition(db, order, status, clock.now())
