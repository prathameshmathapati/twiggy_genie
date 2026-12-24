"""Contract: endpoint, tool names, schemas and authentication."""

import httpx2
import pytest

from app.core import clock
from app.core.config import get_settings
from tests.conftest import IDLI_SAMBAR, order_count

REQUIRED = {
    "search_restaurants", "get_menu", "add_to_cart", "view_cart",
    "preview_order", "place_order", "track_order", "cancel_order",
}
INITIALIZE = {
    "jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}},
}
ACCEPT = {"Accept": "application/json, text/event-stream"}


def _tools(agent):
    return {t.name: t for t in agent.run(lambda client: client.list_tools()).tools}


def test_tool_names_and_typed_schemas(make_agent):
    tools = _tools(make_agent())
    assert set(tools) == REQUIRED  # no more, no less
    for name, tool in tools.items():
        assert tool.description, name
        assert tool.input_schema["type"] == "object", name
        assert tool.output_schema and tool.output_schema["properties"], name
        assert not {"user_id", "user", "token"} & set(tool.input_schema["properties"]), name
    assert tools["place_order"].input_schema["required"] == ["confirmation_id"]
    assert tools["add_to_cart"].input_schema["properties"]["quantity"]["maximum"] == 50
    assert "confirmation_id" in tools["preview_order"].output_schema["required"]
    assert tools["search_restaurants"].annotations.read_only_hint is True
    assert tools["place_order"].annotations.destructive_hint is True


@pytest.mark.parametrize("mode", ["auto", "legacy"])
def test_whole_order_on_old_and_new_protocol(make_agent, mode):
    agent = make_agent(mode=mode, diet="veg", allergens=["peanuts"], budget=500)

    found = agent.ok("search_restaurants", max_price=300, max_eta_minutes=30, min_spice=3)
    dish = found["restaurants"][0]["dishes"][0]
    assert dish["price"] <= 300 and dish["eta_minutes"] <= 30 and dish["veg_type"] == "veg"

    assert agent.ok("add_to_cart", dish_id=dish["dish_id"])["item_count"] == 1
    assert agent.ok("add_to_cart", dish_id=dish["dish_id"], quantity=2, mode="set")["item_count"] == 2
    assert agent.ok("add_to_cart", dish_id=dish["dish_id"], quantity=0, mode="set")["lines"] == []
    assert agent.ok("add_to_cart", dish_id=dish["dish_id"])["subtotal"] == dish["price"]
    assert agent.ok("view_cart")["problems"] == []
    preview = agent.ok("preview_order", max_total=300)
    assert preview["total"] == dish["price"]
    placed = agent.ok("place_order", confirmation_id=preview["confirmation_id"])
    assert placed["status"] == "placed"

    order_id = placed["order"]["order_id"]
    assert agent.ok("track_order", order_id=order_id)["status"] == "PLACED"
    clock.advance(30)
    assert agent.ok("track_order")["status"] == "ACCEPTED"  # no id: the latest order
    assert agent.ok("cancel_order", order_id=order_id)["status"] == "CANCELLED"


def _post(url, headers):
    return httpx2.post(url, json=INITIALIZE, headers=ACCEPT | headers, timeout=10)


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Bearer nonsense"}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer"}],
)
def test_unauthenticated_requests_get_401(server_url, headers):
    response = _post(server_url, headers)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_revoked_and_expired_tokens_stop_working(server_url, make_user):
    revoked, expired = make_user(), make_user()
    assert _post(server_url, revoked.headers).status_code == 200
    revoked.post("/api/auth/logout")
    assert _post(server_url, revoked.headers).status_code == 401
    clock.advance(get_settings().token_ttl_days * 86400)
    assert _post(server_url, expired.headers).status_code == 401


def test_unknown_host_header_is_refused(server_url, make_user):
    response = _post(server_url, make_user().headers | {"Host": "evil.example"})
    assert response.status_code == 421
    assert order_count() == 0


def test_each_call_acts_for_the_token_it_carries(make_agent):
    first, second = make_agent(), make_agent()
    first.ok("add_to_cart", dish_id=IDLI_SAMBAR, quantity=3)
    assert second.ok("view_cart")["lines"] == []
    assert first.ok("view_cart")["item_count"] == 3
