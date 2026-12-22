import pytest

from app.agent import gate


@pytest.mark.parametrize(
    "message",
    ["yes", "Yes!", "YES PLEASE", "yes, place it", "ok place the order", "go ahead", "confirm", "haan",
     "haan ji, order kar do", "हाँ", "Sure 👍"],
)
def test_plain_yes(message):
    assert gate.is_affirmative(message)


@pytest.mark.parametrize(
    "message",
    ["no", "ok", "yes?", "yes but make it two", "yesterday", "not sure", "don't place it", "no, go ahead and cancel",
     "nahi", "yes, to my office address", "place it?", "if it is under 200 then yes", ""],
)
def test_not_a_yes(message):
    assert not gate.is_affirmative(message)


@pytest.mark.parametrize(
    "message, limit",
    [
        ("something spicy under 300 that arrives in 30 minutes", 300),
        ("dinner below ₹350 please", 350),
        ("a dessert under Rs. 150", 150),
        ("budget is 1,500 for the team", 1500),
        ("300 ke andar kuch teekha", 300),
        ("deliver within 30 minutes", None),
        ("under 30min", None),
        ("under 500 kcal", None),
        ("2 chicken biryanis", None),
    ],
)
def test_price_limit(message, limit):
    assert gate.price_limit(message, None) == limit


def test_price_limit_is_kept_replaced_or_lifted():
    assert gate.price_limit("make it spicier", 300) == 300
    assert gate.price_limit("actually under 500", 300) == 500
    assert gate.price_limit("no limit, get the best", 300) is None


@pytest.mark.parametrize(
    "reply, expected",
    [
        ("If this looks good, just reply “yes” to place the order.", True),
        ("Reply **yes** to confirm.", True),
        ("Yes, we deliver there.", False),
        ("Would you like a dosa?", False),
    ],
)
def test_asks_for_yes(reply, expected):
    assert gate.asks_for_yes(reply) is expected
