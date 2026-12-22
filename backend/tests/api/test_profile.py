def test_update_and_clear_budget(make_user):
    user = make_user(budget=300)
    updated = user.patch("/api/profile", {"name": "Ravi", "allergens": ["tree nuts"]}).json()
    assert (updated["name"], updated["allergens"], updated["default_budget"]) == ("Ravi", ["tree_nut"], 300)
    assert user.patch("/api/profile", {"default_budget": None}).json()["default_budget"] is None


def test_default_address_decides_the_city(make_user):
    user = make_user(city="Bengaluru")
    added = user.post("/api/addresses", {"city": "Mumbai", "line1": "Bandra"}).json()
    assert added["is_default"] is False
    assert user.get("/api/restaurants").json()["delivery_city"] == "Bengaluru"

    user.post(f"/api/addresses/{added['id']}/default")
    assert user.get("/api/restaurants").json()["delivery_city"] == "Mumbai"
    assert [a["is_default"] for a in user.get("/api/addresses").json()] == [False, True]


def test_coordinates_must_be_in_the_named_city(make_user):
    response = make_user().post("/api/addresses", {"city": "Pune", "line1": "x", "lat": 28.6, "lng": 77.2})
    assert response.status_code == 422


def test_another_users_address_cannot_be_used(make_user):
    owner, other = make_user(), make_user()
    address_id = owner.get("/api/addresses").json()[0]["id"]
    assert other.post(f"/api/addresses/{address_id}/default").status_code == 404
