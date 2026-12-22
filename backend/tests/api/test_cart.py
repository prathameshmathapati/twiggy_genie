from tests.conftest import IDLI_SAMBAR, MYSORE_DOSA, error_code


def test_add_update_remove_and_clear(make_user):
    user = make_user()
    user.add(IDLI_SAMBAR)
    cart = user.add(IDLI_SAMBAR).json()
    assert (cart["item_count"], cart["subtotal"]) == (2, 572)

    cart = user.add(MYSORE_DOSA).json()
    assert cart["subtotal"] == 915
    cart = user.patch(f"/api/cart/items/{IDLI_SAMBAR}", {"quantity": 1}).json()
    assert cart["subtotal"] == 629
    cart = user.delete(f"/api/cart/items/{MYSORE_DOSA}").json()
    assert [line["dish_id"] for line in cart["lines"]] == [IDLI_SAMBAR]
    cart = user.delete("/api/cart").json()
    assert (cart["lines"], cart["restaurant_id"], cart["subtotal"]) == ([], None, 0)


def test_one_restaurant_per_cart(make_user):
    user = make_user()
    user.add(IDLI_SAMBAR)
    other = user.get("/api/restaurants").json()["restaurants"]
    dish_id = next(r for r in other if r["restaurant_id"] != "R001")["dishes"][0]["dish_id"]

    assert error_code(user.add(dish_id)) == "DIFFERENT_RESTAURANT"
    cart = user.add(dish_id, replace_cart=True).json()
    assert [line["dish_id"] for line in cart["lines"]] == [dish_id]


def test_quantity_limits(make_user):
    user = make_user()
    for quantity in (0, -1, 51):
        assert user.add(IDLI_SAMBAR, quantity).status_code == 422
    user.add(IDLI_SAMBAR, 50)
    assert user.add(IDLI_SAMBAR, 1).status_code == 422
    assert user.patch("/api/cart/items/D0001", {"quantity": 1}).status_code == 404


def test_cart_reports_problems_after_a_profile_change(make_user):
    user = make_user()
    user.add(MYSORE_DOSA)
    user.patch("/api/profile", {"diet": "jain"})
    assert user.get("/api/cart").json()["problems"]
    assert error_code(user.patch(f"/api/cart/items/{MYSORE_DOSA}", {"quantity": 2})) == "DIET_CONFLICT"
    assert user.delete(f"/api/cart/items/{MYSORE_DOSA}").json()["problems"] == []


def test_input_the_database_cannot_hold_is_a_client_error(make_user):
    response = make_user().add("D\x00")
    assert (response.status_code, error_code(response)) == (422, "INVALID_INPUT")
