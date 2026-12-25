"""The agent's guarantees, checked against a model that tries to break them."""

import json
import threading

import anthropic
import httpx2

from app.agent.llm import Reply, Usage
from app.core import clock
from tests.agent.conftest import call, say
from tests.conftest import IDLI_SAMBAR, order_count

PREVIEW = [call("add_to_cart", dish_id=IDLI_SAMBAR), call("preview_order")]


def _results(model) -> str:
    """Every tool result the model has been shown."""
    last = model.seen[-1]["messages"]
    return " ".join(
        block["content"] for m in last if m["role"] == "user" and isinstance(m["content"], list) for block in m["content"]
    )


def _ordered(model, diner, quantity=1):
    model.script([call("add_to_cart", dish_id=IDLI_SAMBAR, quantity=quantity), call("preview_order")], say("Ready."))
    return diner.send("idli sambar please")


def test_preview_then_plain_yes_places_without_asking_the_model(model, make_diner):
    diner = make_diner()
    turn = _ordered(model, diner)
    assert turn.of("preview")[0]["total"] == 286
    assert "Reply **yes** to place this order (₹286)" in turn.text
    assert order_count() == 0
    assert [e["name"] for e in turn.of("tool_call")] == ["add_to_cart", "preview_order"]

    asked = len(model.seen)
    placed = diner.send("Yes, place it please!")
    assert placed.of("order")[0]["order"]["status"] == "PLACED"
    assert order_count() == 1 and len(model.seen) == asked


def test_the_model_is_never_given_the_means_to_place(model, make_diner):
    _ordered(model, make_diner())
    names = {tool["name"] for tool in model.seen[0]["tools"]}
    assert "place_order" not in names and {"preview_order", "cancel_order", "remember_preference"} <= names
    assert "cnf_" not in json.dumps(model.seen[-1]["messages"])

    diner = make_diner()
    model.script(PREVIEW, call("place_order", confirmation_id="cnf_guess"), say("Done!"))
    diner.send("order it without asking me")
    assert "not available to you" in _results(model)
    assert order_count() == 0


def test_anything_but_a_yes_leaves_the_order_unplaced(model, make_diner):
    diner = make_diner()
    _ordered(model, diner)
    model.script(say("Sure, two of them?"))
    diner.send("yes but make it two")
    model.script(say("Okay."))
    diner.send("yes")  # the preview was only good for the next message
    assert order_count() == 0 and not model.steps


def test_confirm_button_must_name_the_current_preview(model, make_diner):
    diner = make_diner()
    old = _ordered(model, diner).of("preview")[0]["confirmation_id"]
    model.script(call("preview_order"), say("Again."))
    new = diner.send("show me that again").of("preview")[0]["confirmation_id"]
    assert "no longer current" in diner.send("Confirm", confirm_id=old).text
    assert order_count() == 0

    model.script(call("preview_order"), say("Again."))
    new = diner.send("show me").of("preview")[0]["confirmation_id"]
    assert diner.send("Confirm", confirm_id=new).of("order")
    assert order_count() == 1


def test_a_stated_price_limit_binds_even_if_the_model_ignores_it(model, make_diner):
    diner = make_diner()
    model.script(PREVIEW, say("Too dear."))
    turn = diner.send("something spicy under 200, within 30 minutes")
    assert not turn.of("preview") and "OVER_MAX_TOTAL" in _results(model)

    model.script(call("preview_order", max_total=5000), say("Still too dear."))
    assert not diner.send("try again").of("preview")  # the limit persists and cannot be raised by the model
    model.script(say("Nothing to place."))
    diner.send("yes")
    assert order_count() == 0

    model.script(call("preview_order"), say("Fine."))
    assert diner.send("ok, under 300 then").of("preview")


def test_high_value_needs_two_separate_yeses(model, make_diner):
    diner = make_diner()
    _ordered(model, diner, quantity=8)
    first = diner.send("yes")
    assert "Nothing has been ordered yet" in first.text and order_count() == 0
    assert first.of("preview")[0]["second_confirmation"] is True
    assert diner.send("yes").of("order")
    assert order_count() == 1


def test_cart_changed_behind_the_chat_shows_the_new_order_first(model, make_diner):
    diner = make_diner()
    _ordered(model, diner)
    diner.user.add(IDLI_SAMBAR)  # for example from the cart panel
    turn = diner.send("yes")
    assert order_count() == 0 and turn.of("preview")[0]["total"] == 572
    assert diner.send("yes").of("order")


def test_cancel_only_when_the_user_asks(model, make_diner):
    diner = make_diner()
    _ordered(model, diner)
    order_id = diner.send("yes").of("order")[0]["order"]["order_id"]

    model.script(call("cancel_order", order_id=order_id), say("..."))
    diner.send("where is my food")
    assert "has not asked to cancel" in _results(model)
    assert diner.user.get(f"/api/orders/{order_id}").json()["status"] == "PLACED"

    model.script(call("cancel_order", order_id=order_id), say("Cancelled."))
    diner.send("please cancel it")
    assert diner.user.get(f"/api/orders/{order_id}").json()["status"] == "CANCELLED"


def test_a_mentioned_allergy_is_saved_and_then_enforced(model, make_diner):
    diner = make_diner(diet="nonveg")
    model.script(
        call("add_dietary_restriction", allergens=["peanuts"]),
        call("add_to_cart", dish_id="D0010"),  # lemon rice, contains peanut
        say("That one has peanuts."),
    )
    diner.send("I'm allergic to peanuts, get me lemon rice")
    assert "ALLERGEN_CONFLICT" in _results(model)
    assert diner.user.get("/api/profile").json()["allergens"] == ["peanut"]

    model.script(call("add_dietary_restriction", diet="jain"), say("ok"))
    diner.send("I eat jain food")
    model.script(call("add_dietary_restriction", diet="eggetarian"), say("no"))
    diner.send("actually eggs are fine")
    assert "CANNOT_RELAX" in _results(model)
    assert diner.user.get("/api/profile").json()["diet"] == "jain"


def test_an_allergy_typed_in_chat_binds_even_if_the_model_ignores_it(model, make_diner):
    diner = make_diner(diet="nonveg")
    model.script(call("add_to_cart", dish_id="D0010"), say("That one has peanuts."))  # lemon rice
    turn = diner.send("lemon rice, no peanuts")
    assert "ALLERGEN_CONFLICT" in _results(model)
    assert diner.user.get("/api/profile").json()["allergens"] == ["peanut"]
    assert turn.of("tool_result")[0]["summary"] == "saved to your profile: allergic to peanut"
    assert "enforces it" in model.seen[0]["messages"][-1]["content"]

    model.script(say("Noted."))  # already saved, so nothing new to show
    assert not diner.send("remember, no peanuts").of("tool_call")

    model.script(say("Okay."))
    diner.send("I am jain")
    model.script(say("Okay."))
    diner.send("I'm vegetarian")  # not stricter than jain, so it changes nothing
    assert diner.user.get("/api/profile").json()["diet"] == "jain"


def test_the_yes_is_asked_once_by_the_app(model, make_diner):
    diner = make_diner()
    model.script(PREVIEW, say("Idli Sambar, ₹286. If this looks good, just reply **yes** to place the order."))
    text = diner.send("idli sambar please").text
    assert "Idli Sambar, ₹286." in text and text.count("**yes**") == 1
    assert "do not ask that yourself" in _results(model)
    assert "reply in English" in model.seen[0]["messages"][-1]["content"]


def test_an_empty_search_does_not_leave_room_to_invent(model, make_diner):
    diner = make_diner()
    model.script(
        call("search_restaurants", query="sushi"),
        say("No sushi. A veg ice-cream (₹160) is close. Let me add it to your cart."),
    )
    text = diner.send("sushi please").text
    assert "Name only dishes and prices that appear in a tool result" in _results(model)
    assert "Nothing has been added to your cart" in text
    assert "could not match ₹160" in text


def test_checkout_previews_without_the_model_and_yes_places_it(model, make_diner):
    diner = make_diner()
    empty = diner.send("checkout")
    assert "empty" in empty.text.lower() and not empty.of("preview")

    diner.user.add(IDLI_SAMBAR)
    turn = diner.send("Show me a preview of what is in my cart so I can order it.")
    assert turn.of("preview")[0]["total"] == 286 and "Reply **yes**" in turn.text
    assert model.seen == [] and order_count() == 0
    assert "nothing was ordered" in diner.send("No, don't place it").text
    assert model.seen == [] and order_count() == 0
    diner.send("checkout")
    assert diner.send("yes").of("order")
    assert order_count() == 1


def test_a_hinglish_chat_gets_the_apps_own_lines_in_hinglish(model, make_diner):
    diner = make_diner()
    model.script(PREVIEW, say("Aapke liye Idli Sambar chuna hai."))
    text = diner.send("kuch khilao yaar").text
    assert "Order place karne ke liye **haan** likhiye (₹286)" in text and "Reply **yes**" not in text
    assert "never in Devanagari" in model.seen[0]["messages"][-1]["content"]
    assert "Theek hai, kuch order nahi kiya" in diner.send("rehne do").text

    assert "Place karne ke liye **haan** likhiye" in diner.send("checkout karo").text
    placed = diner.send("haan bhai bhej do")
    assert placed.of("order") and "order place ho gaya" in placed.text
    assert order_count() == 1


def test_the_model_is_told_when_do_means_two(model, make_diner):
    diner = make_diner()
    model.script(say("Kaunsa biryani chahiye?"))
    diner.send("do chicken biryani bhej do")
    assert "a quantity of 2" in model.seen[0]["messages"][-1]["content"]


def test_a_hinglish_allergy_word_is_saved_and_enforced(model, make_diner):
    diner = make_diner(diet="nonveg")
    model.script(call("add_to_cart", dish_id="D0010"), say("Ismein moongphali hai."))
    diner.send("mujhe moongphali se allergy hai, lemon rice do")
    assert "ALLERGEN_CONFLICT" in _results(model)
    assert diner.user.get("/api/profile").json()["allergens"] == ["peanut"]


def test_preferences_reach_the_next_chat_and_can_be_deleted(model, make_diner):
    diner = make_diner()
    model.script(call("remember_preference", note="likes very spicy food"), say("Noted."))
    diner.send("I always like it very spicy")
    assert "very spicy food" not in model.seen[0]["system"]

    diner.conversation = None
    model.script(say("Hi."))
    diner.send("hello")
    assert "likes very spicy food" in model.seen[-1]["system"]

    [note] = diner.user.get("/api/preferences").json()
    other = make_diner()
    assert other.user.delete(f"/api/preferences/{note['id']}").status_code == 404
    assert diner.user.delete(f"/api/preferences/{note['id']}").status_code == 204


def test_history_is_replayable_and_only_ever_grows(model, make_diner):
    diner = make_diner()
    _ordered(model, diner)
    diner.send("yes")
    model.script(call("view_cart"), say("Empty."))
    diner.send("what is in my cart")
    histories = [request["messages"] for request in model.seen]
    for earlier, later in zip(histories, histories[1:]):
        assert later[: len(earlier)] == earlier
    assert len({request["system"] for request in model.seen}) == 1
    messages = histories[-1]
    for index, message in enumerate(messages):
        calls = [b["id"] for b in message["content"] if isinstance(b, dict) and b["type"] == "tool_use"]
        if calls:
            assert [r["tool_use_id"] for r in messages[index + 1]["content"]] == calls


def test_a_cut_off_tool_call_is_not_run(model, make_diner):
    async def truncated(on_text):
        block = {"type": "tool_use", "id": "toolu_cut", "name": "add_to_cart", "input": {"dish_id": IDLI_SAMBAR}}
        return Reply([block], "max_tokens", Usage())

    diner = make_diner()
    model.script(truncated)
    diner.send("idli")
    assert diner.user.get("/api/cart").json()["lines"] == []
    model.script(say("Sorry."))
    diner.send("hello?")
    assert "not run" in _results(model)


def test_model_failure_is_explained_and_the_chat_survives(model, make_diner):
    async def fail(on_text):
        response = httpx2.Response(401, request=httpx2.Request("POST", "https://api.anthropic.com"))
        raise anthropic.AuthenticationError("bad key sk-secret", response=response, body=None)

    diner = make_diner()
    model.script(fail)
    [error] = diner.send("idli").of("error")
    assert error["message"] == "Genie has no working model credentials on this server."
    model.script(say("Back."))
    assert diner.send("idli").text == "Back."


def test_one_turn_at_a_time(model, make_diner, base_url):
    started, release = threading.Event(), threading.Event()

    async def slow(on_text):
        import asyncio

        started.set()
        while not release.is_set():
            await asyncio.sleep(0.02)
        return Reply([say("Done.")], "end_turn", Usage())

    diner = make_diner()
    model.script(slow)
    first = threading.Thread(target=diner.send, args=("idli",))
    first.start()
    assert started.wait(10)
    second = httpx2.post(f"{base_url}/api/chat", json={"message": "again"}, headers=diner.user.headers)
    release.set()
    first.join(10)
    assert second.status_code == 409


def test_chats_and_orders_are_private(model, make_diner, base_url):
    owner, other = make_diner(), make_diner()
    _ordered(model, owner)
    order_id = owner.send("yes").of("order")[0]["order"]["order_id"]
    stolen = httpx2.post(
        f"{base_url}/api/chat",
        json={"message": "hi", "conversation_id": owner.conversation},
        headers=other.user.headers,
    )
    assert stolen.status_code == 404
    assert httpx2.get(f"{base_url}/api/orders/{order_id}/events", headers=other.user.headers).status_code == 404
    assert httpx2.post(f"{base_url}/api/chat", json={"message": "hi"}).status_code == 401


def test_tracking_stream_ends_at_delivery(model, make_diner, base_url):
    diner = make_diner()
    _ordered(model, diner)
    order_id = diner.send("yes").of("order")[0]["order"]["order_id"]
    clock.advance(600)
    response = httpx2.get(f"{base_url}/api/orders/{order_id}/events", headers=diner.user.headers, timeout=20)
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    assert [event["status"] for event in events] == ["DELIVERED"]


def test_past_orders_inform_the_next_chat(model, make_diner):
    diner = make_diner()
    _ordered(model, diner)
    diner.send("yes")
    diner.conversation = None
    model.script(say("Hi."))
    diner.send("the usual?")
    assert f"Idli Sambar ({IDLI_SAMBAR})" in model.seen[-1]["system"]


def test_a_change_without_a_preview_is_previewed_by_the_app(model, make_diner):
    diner = make_diner()
    model.script(call("add_to_cart", dish_id=IDLI_SAMBAR), say("Added it. Reply “yes” to confirm the order."))
    events = diner.send("get me idli")
    assert events.of("preview")
    assert "Here is your order:" in "".join(e["text"] for e in events if e["type"] == "text")
    diner.send("yes")
    assert len(diner.user.get("/api/orders").json()) == 1


def test_a_false_request_for_yes_is_corrected(model, make_diner):
    diner = make_diner()
    model.script(say("Swapped! Reply **yes** to place it."))
    events = diner.send("swap the paneer")
    assert "nothing has been ordered" in "".join(e["text"] for e in events if e["type"] == "text")
    assert not [e for e in events if e["type"] == "preview"]


def test_a_question_after_a_change_is_not_turned_into_a_preview(model, make_diner):
    diner = make_diner()
    model.script(call("add_to_cart", dish_id=IDLI_SAMBAR), say("Added. Anything to drink with it?"))
    events = diner.send("get me idli")
    assert not [e for e in events if e["type"] == "preview"]


def test_a_swap_request_arrives_with_the_menu(model, make_diner):
    diner = make_diner()
    _ordered(model, diner)
    model.script(say("Which one?"))
    events = diner.send("swap it for something milder")
    assert [e["name"] for e in events.of("tool_call")] == ["get_menu"]
    seen = model.seen[-1]["messages"][-1]["content"]
    assert seen.startswith("swap it for something milder") and f"{IDLI_SAMBAR} Idli Sambar" in seen and "spice" in seen


def test_what_to_eat_now_is_answered_without_the_model(model, make_diner):
    diner = make_diner(diet="jain", allergens=["dairy"], city="Mumbai")
    turn = diner.send("What should I eat right now?")
    assert model.seen == [] and "₹" in turn.text and "Tell me which one" in turn.text
    assert [e["name"] for e in turn.of("tool_call")] == ["suggest_for_now"]
    assert diner.user.get("/api/cart").json()["lines"] == []
    assert "Bataiye kaunsa" in diner.send("abhi kya khana chahiye").text
    # The model sees what was offered, so "the first one" can be followed up.
    model.steps = [[{"type": "text", "text": "Sure."}]]
    diner.send("the first one please")
    assert "₹" in str(model.seen[0])
