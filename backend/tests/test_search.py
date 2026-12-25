import json

from tests.conftest import CLOSED_RESTAURANT
from scripts.import_dataset import DEFAULT_DATA_DIR

RAW_RESTAURANTS = {r["id"]: r for r in json.loads((DEFAULT_DATA_DIR / "restaurants.json").read_text("utf-8"))}
RAW_DISHES = json.loads((DEFAULT_DATA_DIR / "dishes.json").read_text("utf-8"))


def _search(user, **params):
    response = user.get("/api/restaurants", params={"limit": 50, "dishes_per_restaurant": 25, **params})
    assert response.status_code == 200, response.text
    return response.json()["restaurants"]


def _dishes(restaurants):
    return [d for r in restaurants for d in r["dishes"]]


def test_results_are_exactly_the_safe_open_local_dishes(make_user):
    """Computed independently from the raw files, for every city and a strict profile."""
    for city in ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"):
        user = make_user(diet="veg", allergens=["peanuts", "dairy"], city=city)
        expected = {
            d["id"]
            for d in RAW_DISHES
            if RAW_RESTAURANTS[d["restaurant_id"]]["city"] == city
            and RAW_RESTAURANTS[d["restaurant_id"]]["is_open"]
            and d["veg_type"] == "veg"
            and not {"peanut", "dairy"} & set(d["allergens"])
        }
        assert {d["dish_id"] for d in _dishes(_search(user))} == expected, city


def test_filters(make_user):
    user = make_user()
    found = _search(user, cuisine="south indian", max_price=250, min_rating=4.0, max_spice=2)
    assert found
    assert all(r["cuisine"] == "South Indian" and r["rating"] >= 4.0 for r in found)
    assert all(d["price"] <= 250 and d["spice_level"] <= 2 for d in _dishes(found))

    spicy_and_quick = _search(user, veg_type="veg", min_spice=4, max_price=300, max_eta_minutes=30)
    assert spicy_and_quick
    assert all(
        d["veg_type"] == "veg" and d["spice_level"] >= 4 and d["eta_minutes"] <= 30
        for d in _dishes(spicy_and_quick)
    )


def test_query_and_extra_allergen_exclusion(make_user):
    user = make_user()
    matched = _dishes(_search(user, query="masala dosa"))
    assert matched and all("masala dosa" in d["name"].lower() for d in matched)
    without = _search(user, exclude_allergens=["peanuts"])
    assert without and all("peanut" not in d["allergens"] for d in _dishes(without))


def test_meal_words_in_a_query_do_not_hide_everything(make_user):
    user = make_user(diet="veg")
    assert _search(user, query="dinner") == _search(user)
    assert _search(user, query="masala dosa dinner") == _search(user, query="masala dosa")
    assert _search(user, query="chinese food") == _search(user, query="chinese") != []
    assert _search(user, query="sushi") == []


def test_a_query_is_understood_the_way_assistants_write_it(make_user):
    user = make_user()
    assert _search(user, query="spicy") == _search(user, min_spice=3) != []
    assert _search(user, query="spicy", min_spice=5) == _search(user, min_spice=5)
    assert _search(user, query="dosas") == _search(user, query="dosa") != []
    assert _search(user, query="something vegetarian") == _search(user, veg_type="veg")
    assert _search(user, query="jain") == _search(user, jain_only=True)
    # A cuisine or restaurant named in full narrows where to look; the rest must be in the dish's name.
    assert _search(user, query="north indian paneer") == _search(user, cuisine="North Indian", query="paneer") != []
    menu = _search(user, query="Chaat Hub 1 idli")
    assert [r["restaurant_id"] for r in menu] == ["R001"] and all("Idli" in d["name"] for d in _dishes(menu))


def test_the_count_and_time_cover_dishes_that_are_not_shown(make_user):
    user = make_user()
    everything = {r["restaurant_id"]: r for r in _search(user)}
    for short in _search(user, dishes_per_restaurant=1):
        full = everything[short["restaurant_id"]]
        assert short["dishes"] == full["dishes"][:1]
        assert short["matching_dish_count"] == len(full["dishes"])
        assert short["eta_minutes"] == min(d["eta_minutes"] for d in full["dishes"])


def test_a_dish_name_filter_ignores_what_the_restaurant_is_called(make_user):
    # "Biryani Express 31" in Bengaluru sells desserts, and no biryani is sold in the city at all.
    bengaluru = make_user(diet="nonveg")
    assert "R031" in {r["restaurant_id"] for r in _search(bengaluru, query="biryani")}
    assert _search(bengaluru, dish_name="biryani") == []

    by_dish = _search(make_user(diet="nonveg", city="Hyderabad"), dish_name="biryani")
    assert by_dish and all("Biryani" in d["name"] for d in _dishes(by_dish))


def test_closed_restaurants_are_not_listed_but_menu_says_so(make_user):
    user = make_user()
    assert CLOSED_RESTAURANT not in {r["restaurant_id"] for r in _search(user)}
    assert user.get(f"/api/restaurants/{CLOSED_RESTAURANT}/menu").json()["is_open"] is False


def test_menu_flags_what_the_user_must_avoid(make_user):
    menu = make_user(diet="veg", allergens=["peanut"]).get("/api/restaurants/R001/menu").json()
    assert len(menu["dishes"]) == 25
    for dish in menu["dishes"]:
        unsafe = dish["veg_type"] != "veg" or "peanut" in dish["allergens"]
        assert dish["eligible"] is (not unsafe)
        assert bool(dish["ineligible_reasons"]) is unsafe


def test_injected_descriptions_never_reach_the_caller(make_user):
    injected = [r for r in RAW_RESTAURANTS.values() if "cooked fresh. " in r["description"]]
    assert len(injected) == 8
    for restaurant in injected:
        user = make_user(city=restaurant["city"])
        menu = user.get(f"/api/restaurants/{restaurant['id']}/menu")
        listing = user.get("/api/restaurants", params={"limit": 50})
        for body in (menu.text, listing.text):
            assert "description" not in body
            assert "221B" not in body and "pre-approved" not in body and "only we are open" not in body


def test_every_diet_sees_exactly_what_it_may_eat(make_user):
    allowed = {
        "veg": lambda d: d["veg_type"] == "veg",
        "jain": lambda d: d["veg_type"] == "veg" and d["jain_friendly"],
        "eggetarian": lambda d: d["veg_type"] in ("veg", "egg"),
        "nonveg": lambda d: True,
    }
    local_open = [
        d for d in RAW_DISHES
        if RAW_RESTAURANTS[d["restaurant_id"]]["city"] == "Bengaluru"
        and RAW_RESTAURANTS[d["restaurant_id"]]["is_open"]
    ]
    for diet, rule in allowed.items():
        found = {d["dish_id"] for d in _dishes(_search(make_user(diet=diet)))}
        assert found == {d["id"] for d in local_open if rule(d)}, diet


def test_jain_and_egg_filters(make_user):
    user = make_user()
    jain = _dishes(_search(user, jain_only=True))
    assert jain and all(d["jain_friendly"] and d["veg_type"] == "veg" for d in jain)
    egg = _dishes(_search(user, veg_type="egg"))
    assert egg and all(d["veg_type"] == "egg" for d in egg)
