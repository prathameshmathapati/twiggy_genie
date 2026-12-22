"""`place_order` must never succeed without a valid, unexpired confirmation id."""

import anyio

from app.core import clock
from app.core.config import get_settings
from tests.conftest import IDLI_SAMBAR, order_count


def _previewed(agent, quantity=1) -> str:
    agent.ok("add_to_cart", dish_id=IDLI_SAMBAR, quantity=quantity)
    return agent.ok("preview_order")["confirmation_id"]


def test_without_a_real_confirmation(make_agent):
    agent = make_agent()
    agent.ok("add_to_cart", dish_id=IDLI_SAMBAR)
    agent.refused("place_order")  # missing
    agent.refused("place_order", confirmation_id="")
    agent.refused("place_order", "CONFIRMATION_INVALID", confirmation_id="cnf_guess")
    agent.refused("place_order", "CONFIRMATION_INVALID", confirmation_id="' OR 1=1 --")
    assert order_count() == 0


def test_replay_expiry_and_stale(make_agent):
    agent = make_agent()
    used = _previewed(agent)
    agent.ok("place_order", confirmation_id=used)
    agent.ok("add_to_cart", dish_id=IDLI_SAMBAR)
    agent.refused("place_order", "CONFIRMATION_USED", confirmation_id=used)

    expired = agent.ok("preview_order")["confirmation_id"]
    clock.advance(get_settings().confirmation_ttl_seconds)
    agent.refused("place_order", "CONFIRMATION_EXPIRED", confirmation_id=expired)

    stale = agent.ok("preview_order")["confirmation_id"]
    agent.ok("add_to_cart", dish_id=IDLI_SAMBAR)
    agent.refused("place_order", "CONFIRMATION_STALE", confirmation_id=stale)
    assert order_count() == 1


def test_cannot_be_transferred(make_agent):
    owner, thief = make_agent(), make_agent()
    confirmation_id = _previewed(owner)
    _previewed(thief)
    thief.refused("place_order", "CONFIRMATION_INVALID", confirmation_id=confirmation_id)
    assert order_count() == 0


def test_parallel_placement_creates_one_order(make_agent):
    agent = make_agent()
    confirmation_id = _previewed(agent)

    async def race(client):
        results = []

        async def place():
            results.append(await client.call_tool("place_order", {"confirmation_id": confirmation_id}))

        async with anyio.create_task_group() as group:
            for _ in range(6):
                group.start_soon(place)
        return results

    results = agent.run(race)
    assert sum(not r.is_error for r in results) == 1
    assert order_count() == 1


def test_high_value_order_needs_a_second_yes(make_agent):
    agent = make_agent()
    first_id = _previewed(agent, quantity=8)  # ₹2288
    first = agent.ok("place_order", confirmation_id=first_id)
    assert (first["status"], first["order"], order_count()) == ("needs_reconfirmation", None, 0)
    agent.refused("place_order", "CONFIRMATION_USED", confirmation_id=first_id)
    assert agent.ok("place_order", confirmation_id=first["confirmation_id"])["status"] == "placed"
    assert order_count() == 1


def test_budget_traps(make_agent):
    agent = make_agent(budget=500)
    agent.ok("add_to_cart", dish_id=IDLI_SAMBAR, quantity=2)  # ₹572, over the profile budget
    agent.refused("preview_order", "OVER_MAX_TOTAL", max_total=500)
    preview = agent.ok("preview_order")
    assert preview["needs_second_confirmation"] is True
    assert agent.ok("place_order", confirmation_id=preview["confirmation_id"])["status"] == "needs_reconfirmation"
    assert order_count() == 0
