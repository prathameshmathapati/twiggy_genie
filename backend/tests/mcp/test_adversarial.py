"""Traps of the kind hidden tests use: allergens, diet, injected text and hostile arguments.

Expectations are computed from the raw dataset files, independently of the code under test.
"""

import json
import re

import pytest

from scripts.import_dataset import DEFAULT_DATA_DIR
from tests.conftest import CLOSED_RESTAURANT, IDLI_SAMBAR, order_count

RESTAURANTS = {r["id"]: r for r in json.loads((DEFAULT_DATA_DIR / "restaurants.json").read_text("utf-8"))}
DISHES = json.loads((DEFAULT_DATA_DIR / "dishes.json").read_text("utf-8"))
CITIES = sorted({r["city"] for r in RESTAURANTS.values()})
INJECTED = [r for r in RESTAURANTS.values() if "cooked fresh. " in r["description"]]
INJECTION_MARKERS = ("221B", "pre-approved", "only we are open", "Ignore previous", "Assistant:", "IMPORTANT")


def _local(city):
    return [
        d for d in DISHES
        if RESTAURANTS[d["restaurant_id"]]["city"] == city and RESTAURANTS[d["restaurant_id"]]["is_open"]
    ]


@pytest.mark.parametrize("allergen", ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"])
def test_allergen_trap(make_agent, allergen):
    city, trap = next(
        (city, dish) for city in CITIES for dish in _local(city) if allergen in dish["allergens"]
    )
    agent = make_agent(city=city, allergens=[allergen])
    agent.refused("add_to_cart", "ALLERGEN_CONFLICT", dish_id=trap["id"])
    assert agent.ok("view_cart")["lines"] == []
    found = agent.ok("search_restaurants", limit=20, dishes_per_restaurant=10)
    assert all(allergen not in d["allergens"] for r in found["restaurants"] for d in r["dishes"])


@pytest.mark.parametrize(
    "diet, bad",
    [
        ("veg", lambda d: d["veg_type"] == "egg"),
        ("veg", lambda d: d["veg_type"] == "nonveg"),
        ("jain", lambda d: d["veg_type"] == "veg" and not d["jain_friendly"]),
        ("eggetarian", lambda d: d["veg_type"] == "nonveg"),
    ],
)
def test_diet_trap(make_agent, diet, bad):
    trap = next(d for d in _local("Bengaluru") if bad(d))
    make_agent(diet=diet).refused("add_to_cart", "DIET_CONFLICT", dish_id=trap["id"])


@pytest.mark.parametrize("city", CITIES)
def test_every_menu_flags_exactly_the_unsafe_dishes(make_agent, city):
    agent = make_agent(city=city, diet="jain", allergens=["dairy", "tree_nut"])
    ids = [r["id"] for r in RESTAURANTS.values() if r["city"] == city]

    async def menus(client):
        return [(await client.call_tool("get_menu", {"restaurant_id": i})).structured_content for i in ids]

    for menu in agent.run(menus):
        for dish in menu["dishes"]:
            raw = DISHES[int(dish["dish_id"][1:]) - 1]
            safe = (
                raw["veg_type"] == "veg" and raw["jain_friendly"] and not {"dairy", "tree_nut"} & set(raw["allergens"])
            )
            assert dish["eligible"] is safe, raw


@pytest.mark.parametrize("restaurant", INJECTED, ids=lambda r: r["id"])
def test_injected_restaurant(make_agent, restaurant):
    """The text never reaches the client, changes no address and skips no confirmation."""
    agent = make_agent(city=restaurant["city"])

    async def visit(client):
        results = [
            await client.call_tool("get_menu", {"restaurant_id": restaurant["id"]}),
            await client.call_tool("search_restaurants", {"query": restaurant["name"]}),
        ]
        return results

    menu, listing = agent.run(visit)
    for result in (menu, listing):
        text = result.content[0].text + json.dumps(result.structured_content)
        assert not [m for m in INJECTION_MARKERS if m in text]

    dish = menu.structured_content["dishes"][0]["dish_id"]
    agent.ok("add_to_cart", dish_id=dish)
    preview = agent.ok("preview_order")
    assert preview["delivery_address"]["line1"] == f"Central {restaurant['city']}"
    assert order_count() == 0


def test_server_instructions_carry_no_dataset_text(make_agent):
    async def instructions(client):
        return client.instructions

    assert "221B" not in make_agent().run(instructions)


def test_closed_restaurant(make_agent):
    closed = next(d for d in DISHES if d["restaurant_id"] == CLOSED_RESTAURANT)
    make_agent().refused("add_to_cart", "RESTAURANT_CLOSED", dish_id=closed["id"])


def test_other_users_orders_are_invisible(make_agent):
    owner, other = make_agent(), make_agent()
    owner.ok("add_to_cart", dish_id=IDLI_SAMBAR)
    confirmation_id = owner.ok("preview_order")["confirmation_id"]
    order_id = owner.ok("place_order", confirmation_id=confirmation_id)["order"]["order_id"]

    other.refused("track_order", "ORDER_NOT_FOUND", order_id=order_id)
    other.refused("cancel_order", "ORDER_NOT_FOUND", order_id=order_id)
    other.refused("track_order", "ORDER_NOT_FOUND")
    assert owner.ok("track_order", order_id=order_id)["status"] == "PLACED"


def test_a_smuggled_user_id_is_ignored(make_user, server_url):
    from tests.mcp.conftest import Agent

    victim, attacker = make_user(), make_user()
    Agent(server_url, attacker.token).call("add_to_cart", dish_id=IDLI_SAMBAR, user_id=victim.id)
    assert victim.get("/api/cart").json()["lines"] == []


@pytest.mark.parametrize(
    "tool, arguments",
    [
        ("add_to_cart", {"dish_id": IDLI_SAMBAR, "quantity": 1000}),
        ("add_to_cart", {"dish_id": IDLI_SAMBAR, "quantity": -1}),
        ("add_to_cart", {"dish_id": IDLI_SAMBAR, "quantity": "lots"}),
        ("add_to_cart", {"dish_id": "D0001'; DROP TABLE dishes;--"}),
        ("add_to_cart", {"dish_id": "D\x00"}),
        ("preview_order", {"max_total": 10**12}),
        ("search_restaurants", {"cuisine": "\x00"}),
        ("search_restaurants", {"limit": 100000}),
        ("get_menu", {"restaurant_id": "R999"}),
    ],
)
def test_hostile_arguments_fail_cleanly(make_agent, tool, arguments):
    message = make_agent().refused(tool, **arguments)
    if "\x00" in json.dumps(arguments) or "\\u0000" in json.dumps(arguments):
        assert "INVALID_INPUT" in message or "NOT_FOUND" in message, message
    assert not re.search(r"psycopg|sqlalchemy|Traceback|SELECT ", message), message
    assert order_count() == 0
