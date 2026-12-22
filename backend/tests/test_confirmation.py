"""No order without a valid, unexpired confirmation."""

from contextlib import contextmanager

from app.core import clock
from app.core.config import get_settings
from app.db.base import unit_of_work
from app.db.models import Dish, Restaurant
from tests.conftest import IDLI_SAMBAR, LEMON_RICE, MYSORE_DOSA, error_code, order_count


def _previewed(user, dish_id=IDLI_SAMBAR, quantity=1) -> str:
    assert user.add(dish_id, quantity).status_code == 200
    return user.preview().json()["confirmation_id"]


def _refused(response, code):
    assert (response.status_code, error_code(response)) == (409, code), response.text


@contextmanager
def _temporarily(model, key, field, value):
    with unit_of_work() as db:
        original = getattr(db.get(model, key), field)
        setattr(db.get(model, key), field, value)
    try:
        yield
    finally:
        with unit_of_work() as db:
            setattr(db.get(model, key), field, original)


def test_normal_order_empties_the_cart(make_user):
    user = make_user()
    result = user.place(_previewed(user)).json()
    assert result["status"] == "placed"
    assert result["order"]["total"] == 286
    assert user.get("/api/cart").json()["lines"] == []
    assert order_count() == 1


def test_no_confirmation_no_order(make_user):
    user = make_user()
    user.add(IDLI_SAMBAR)
    assert user.post("/api/orders", {}).status_code == 422
    _refused(user.place("cnf_made_up"), "CONFIRMATION_INVALID")
    assert order_count() == 0


def test_cannot_be_replayed(make_user):
    user = make_user()
    confirmation_id = _previewed(user)
    user.place(confirmation_id)
    user.add(IDLI_SAMBAR)
    _refused(user.place(confirmation_id), "CONFIRMATION_USED")
    assert order_count() == 1


def test_expires(make_user):
    user = make_user()
    confirmation_id = _previewed(user)
    clock.advance(get_settings().confirmation_ttl_seconds)
    _refused(user.place(confirmation_id), "CONFIRMATION_EXPIRED")
    assert order_count() == 0


def test_cart_change_invalidates(make_user):
    user = make_user()
    confirmation_id = _previewed(user)
    user.add(IDLI_SAMBAR)
    _refused(user.place(confirmation_id), "CONFIRMATION_STALE")

    confirmation_id = user.preview().json()["confirmation_id"]
    user.patch(f"/api/cart/items/{IDLI_SAMBAR}", {"quantity": 1})
    _refused(user.place(confirmation_id), "CONFIRMATION_STALE")
    assert order_count() == 0


def test_only_the_latest_preview_counts(make_user):
    user = make_user()
    first = _previewed(user)
    second = user.preview().json()["confirmation_id"]
    _refused(user.place(first), "CONFIRMATION_STALE")
    assert user.place(second).json()["status"] == "placed"


def test_address_change_invalidates(make_user):
    user = make_user()
    confirmation_id = _previewed(user)
    user.post("/api/addresses", {"city": "Bengaluru", "line1": "Office", "lat": 12.95, "lng": 77.6, "make_default": True})
    _refused(user.place(confirmation_id), "CONFIRMATION_STALE")


def test_price_change_invalidates(make_user):
    user = make_user()
    confirmation_id = _previewed(user)
    with _temporarily(Dish, IDLI_SAMBAR, "price", 999):
        _refused(user.place(confirmation_id), "CONFIRMATION_STALE")
    assert order_count() == 0


def test_guardrails_run_again_at_placement(make_user):
    user = make_user()
    confirmation_id = _previewed(user, LEMON_RICE)
    user.patch("/api/profile", {"allergens": ["peanuts"]})
    _refused(user.place(confirmation_id), "ALLERGEN_CONFLICT")

    user.patch("/api/profile", {"allergens": [], "diet": "jain"})
    user.delete("/api/cart")
    user.patch("/api/profile", {"diet": "nonveg"})
    confirmation_id = _previewed(user, MYSORE_DOSA)
    user.patch("/api/profile", {"diet": "jain"})
    _refused(user.place(confirmation_id), "DIET_CONFLICT")

    user.patch("/api/profile", {"diet": "nonveg"})
    confirmation_id = user.preview().json()["confirmation_id"]
    with _temporarily(Restaurant, "R001", "is_open", False):
        _refused(user.place(confirmation_id), "RESTAURANT_CLOSED")
    assert order_count() == 0


def test_another_users_confirmation_is_useless(make_user):
    owner, thief = make_user(), make_user()
    confirmation_id = _previewed(owner)
    thief.add(IDLI_SAMBAR)
    thief.preview()
    _refused(thief.place(confirmation_id), "CONFIRMATION_INVALID")
    assert owner.place(confirmation_id).json()["status"] == "placed"


def _assert_needs_two_steps(user, confirmation_id):
    first = user.place(confirmation_id).json()
    assert first["status"] == "needs_reconfirmation"
    assert first["order"] is None
    assert order_count() == 0
    _refused(user.place(confirmation_id), "CONFIRMATION_USED")
    second = user.place(first["confirmation_id"]).json()
    assert second["status"] == "placed"
    assert order_count() == 1


def test_over_2000_needs_a_second_confirmation(make_user):
    user = make_user()
    user.add(IDLI_SAMBAR, 8)  # ₹2288
    preview = user.preview().json()
    assert preview["needs_second_confirmation"] is True
    _assert_needs_two_steps(user, preview["confirmation_id"])


def test_over_profile_budget_needs_a_second_confirmation(make_user):
    user = make_user(budget=200)
    _assert_needs_two_steps(user, _previewed(user))


def test_budget_lowered_after_preview_still_asks_again(make_user):
    user = make_user()
    confirmation_id = _previewed(user)
    user.patch("/api/profile", {"default_budget": 100})
    _assert_needs_two_steps(user, confirmation_id)


def test_threshold_is_strictly_above(make_user, monkeypatch):
    user = make_user()
    user.add(IDLI_SAMBAR)
    monkeypatch.setattr(get_settings(), "high_value_threshold", 286)
    assert user.preview().json()["needs_second_confirmation"] is False
    monkeypatch.setattr(get_settings(), "high_value_threshold", 285)
    assert user.preview().json()["needs_second_confirmation"] is True


def test_limit_given_for_this_order_is_hard(make_user):
    user = make_user()
    user.add(IDLI_SAMBAR, 2)  # ₹572
    _refused(user.preview(max_total=300), "OVER_MAX_TOTAL")
    assert user.preview(max_total=600).status_code == 200


def test_empty_cart_cannot_be_previewed(make_user):
    _refused(make_user().preview(), "CART_EMPTY")


def test_a_refused_limit_retires_the_earlier_confirmation(make_user):
    """Preview, then "keep it under 300": the first ID must not still place the dearer order."""
    user = make_user()
    earlier = _previewed(user, IDLI_SAMBAR, 2)  # ₹572
    _refused(user.preview(max_total=300), "OVER_MAX_TOTAL")
    _refused(user.place(earlier), "CONFIRMATION_STALE")
    assert order_count() == 0
