from tests.conftest import IDLI_SAMBAR


def test_carts_are_private(make_user):
    first, second = make_user(), make_user()
    first.add(IDLI_SAMBAR, 3)
    assert second.get("/api/cart").json()["lines"] == []
    second.delete("/api/cart")
    assert first.get("/api/cart").json()["item_count"] == 3


def test_orders_are_private(make_user):
    owner, other = make_user(), make_user()
    order_id = owner.order()["order_id"]

    assert other.get("/api/orders").json() == []
    assert other.get(f"/api/orders/{order_id}").status_code == 404
    assert other.post(f"/api/orders/{order_id}/cancel").status_code == 404
    assert owner.get(f"/api/orders/{order_id}").json()["status"] == "PLACED"
    assert [o["order_id"] for o in owner.get("/api/orders").json()] == [order_id]
