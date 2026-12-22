"""Many simultaneous requests from one user, against real row locks."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.core.errors import DomainError
from app.db.base import unit_of_work
from app.db.models import Cart
from app.domain import cart, confirmations, orders
from tests.conftest import IDLI_SAMBAR, order_count

WORKERS = 10


def _race(action):
    """Run `action` in several transactions at once; return successes and error codes."""
    start = Barrier(WORKERS)

    def attempt(_):
        start.wait(timeout=10)
        try:
            with unit_of_work() as db:
                return ("ok", action(db))
        except DomainError as error:
            return ("error", error.code)

    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(attempt, range(WORKERS)))
    return [r for kind, r in results if kind == "ok"], [r for kind, r in results if kind == "error"]


def test_one_confirmation_places_one_order(make_user):
    user = make_user()
    user.add(IDLI_SAMBAR)
    confirmation_id = user.preview().json()["confirmation_id"]
    user_id = user.id

    placed, errors = _race(lambda db: confirmations.place(db, user_id, confirmation_id))

    assert len(placed) == 1
    assert errors == ["CONFIRMATION_USED"] * (WORKERS - 1)
    assert order_count() == 1


def test_parallel_adds_are_not_lost(make_user):
    user_id = make_user().id
    done, errors = _race(lambda db: cart.add_item(db, user_id, IDLI_SAMBAR, 1))
    assert (len(done), errors) == (WORKERS, [])
    with unit_of_work() as db:
        assert cart.view(db, user_id).item_count == WORKERS


def test_an_order_is_cancelled_once(make_user):
    user = make_user()
    order_id = user.order()["order_id"]
    user_id = user.id
    done, errors = _race(lambda db: orders.cancel(db, user_id, order_id))
    assert (len(done), errors) == (1, ["CANNOT_CANCEL"] * (WORKERS - 1))


def test_reading_the_cart_while_it_is_being_filled(make_user):
    """An unlocked read can see the cart row from before an add, and the items from after it."""
    user = make_user()
    user.add(IDLI_SAMBAR)
    with unit_of_work() as db:
        older_row = Cart(user_id=user.id, restaurant_id=None, version=0)
        current = cart.state(db, user.id, older_row)
        assert current.eta_minutes > 0 and current.restaurant is not None
        assert current.violations() == []
