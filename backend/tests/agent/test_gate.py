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
        ("biryani delivered within 30-40 minutes please", None),
        ("within 30 to 45 mins", None),
        ("lunch for a team of up to 10 people", None),
        ("max 12 pieces of momos", None),
        ("feed up to 100 people", None),
        ("within 20", None),
        ("under 300 for 10 people", 300),
        ("under Rs 40", 40),
        ("₹45 or less", 45),
        ("max 500 please", 500),
    ],
)
def test_price_limit(message, limit):
    assert gate.price_limit(message, None) == limit


def test_price_limit_is_kept_replaced_or_lifted():
    assert gate.price_limit("make it spicier", 300) == 300
    assert gate.price_limit("actually under 500", 300) == 500
    assert gate.price_limit("no limit, get the best", 300) is None


@pytest.mark.parametrize(
    "message, words",
    [
        ("something spicy under 300, no peanuts, I am vegetarian", ["peanuts"]),
        ("chinese food, I am allergic to soy", ["soy"]),
        ("I'm allergic to peanuts, soy and eggs", ["peanuts", "soy", "eggs"]),
        ("allergic to soy, egg fried rice please", ["soy"]),
        ("I have a nut and dairy allergy", ["nut", "dairy"]),
        ("i’m lactose intolerant", ["lactose"]),
        ("something gluten-free", ["gluten"]),
        ("lunch without nuts please", ["nuts"]),
        ("mujhe peanut se allergy hai", ["peanut"]),
        ("I can't eat prawns", ["prawns"]),
        ("I am not allergic to peanuts", []),
        ("I don't have a nut allergy", []),
        ("no peanut allergy here", []),
        ("peanut se allergy nahi hai", []),
        ("no egg fried rice, get the veg one", []),
        ("egg fried rice please", []),
        ("coconut chutney and a dosa", []),
        ("I want prawn curry", []),
    ],
)
def test_stated_allergens(message, words):
    assert gate.stated_allergens(message) == words


@pytest.mark.parametrize(
    "message, diet",
    [
        ("I am vegetarian", "vegetarian"),
        ("I'm a pure veg person", "veg"),
        ("we are jain", "jain"),
        ("I eat jain food", "jain"),
        ("main veg hoon", "veg"),
        ("I'm not vegetarian", None),
        ("one veg biryani", None),
        ("main veg dishes please", None),
    ],
)
def test_stated_diet(message, diet):
    assert gate.stated_diet(message) == diet


@pytest.mark.parametrize(
    "message, language",
    [
        ("jain food, gluten free", "English"),
        ("a vegetarian dinner without dairy under 350", "English"),
        ("kuch teekha khilao", "Hinglish in Latin letters"),
        ("300 ke andar", "Hinglish in Latin letters"),
        ("कुछ तीखा", "Hindi in Devanagari script"),
    ],
)
def test_reply_language(message, language):
    assert gate.reply_language(message) == language


@pytest.mark.parametrize(
    "message, expected",
    [
        ("Show me a preview of what is in my cart so I can order it.", True),
        ("checkout", True),
        ("Check out my cart please", True),
        ("preview my order", True),
        ("check out the dosas near me", False),
        ("add a dosa and checkout", False),
    ],
)
def test_asks_to_check_out(message, expected):
    assert gate.asks_to_check_out(message) is expected


@pytest.mark.parametrize("message", ["haan bhai kar do", "haanji", "bilkul", "bhej do", "mangwa do", "pakka, order kar do"])
def test_hinglish_yes(message):
    assert gate.is_affirmative(message)


@pytest.mark.parametrize("message", ["nahi chahiye", "rehne do", "abhi nahi", "mat bhejo"])
def test_hinglish_no(message):
    assert gate.is_plain_no(message) and not gate.is_affirmative(message)


def test_hinglish_limits_allergies_and_swaps():
    assert gate.price_limit("300 se neeche kuch dikhao", None) == 300
    assert gate.price_limit("250 ke neeche", None) == 250
    assert gate.stated_allergens("mujhe moongphali se allergy hai") == ["moongphali"]
    assert gate.stated_allergens("peanut mat daalna") == ["peanut"]
    assert gate.stated_allergens("main anda nahi khata") == ["anda"]
    assert gate.stated_allergens("bina doodh ke kuch") == ["doodh"]
    assert gate.stated_allergens("kaju se allergy nahi hai") == []
    assert gate.asks_to_swap("paneer hata ke kuch kam teekha do")
    assert not gate.asks_to_swap("dosa hata do")
    cart = [{"name": "Paneer Butter Masala", "spice_level": 1}]
    menu = [{"name": "Paneer Tikka", "spice_level": 0}, {"name": "Dal Makhani", "spice_level": 0}]
    picked = gate.swap_choices("paneer hata ke kuch kam teekha do", cart, menu)
    assert [d["name"] for d in picked] == ["Dal Makhani"]


@pytest.mark.parametrize(
    "message, expected",
    [
        ("do chicken biryani bhej do", 2),
        ("isko do kar do", 2),
        ("teen masala dosa mangwa do", 3),
        ("ek masala dosa mangwa do", None),
        ("order kar do", None),
        ("jaldi bhej do na", None),
        ("do sau se kam kuch dikhao", None),
    ],
)
def test_hinglish_quantity(message, expected):
    assert gate.hinglish_quantity(message) == expected


def test_the_chat_keeps_its_language_through_a_bare_answer():
    hinglish = gate.chat_language("kuch teekha khilao", None)
    assert hinglish.startswith("Hinglish")
    for message in ("yes", "checkout", "No, don't place it", "paneer tikka"):
        assert gate.chat_language(message, hinglish) == hinglish
    assert gate.chat_language("Confirm order", hinglish, pressed_button=True) == hinglish
    assert gate.chat_language("show me a dosa instead please", hinglish) == "English"


def test_only_a_flat_promise_to_add_counts():
    assert gate.promises_to_add("A kathi roll is close. Let me add two of them to your cart.")
    assert not gate.promises_to_add("Tell me which one and I'll add it to your cart.")
    assert not gate.promises_to_add("If any sound good, just say and I will add them.")


def test_prices_the_model_was_never_told_are_noticed():
    seen = '{"price":92,"total":1500}'
    assert gate.unverified_prices("A roll at ₹92, ₹1,500 in all.", seen) == []
    assert gate.unverified_prices("A veg ice-cream (₹160).", seen) == ["160"]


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


def test_swap_choices_drop_what_is_swapped_out_and_anything_as_spicy():
    cart = [{"name": "Paneer Butter Masala", "spice_level": 1}]
    menu = [
        {"name": "Paneer Tikka", "spice_level": 0},
        {"name": "Dal Makhani", "spice_level": 0},
        {"name": "Chole", "spice_level": 3},
    ]
    picked = gate.swap_choices("swap the paneer for something less spicy", cart, menu)
    assert [d["name"] for d in picked] == ["Dal Makhani"]
    assert len(gate.swap_choices("swap it for something else", cart, menu)) == 3


@pytest.mark.parametrize(
    "message",
    ["What should I eat right now?", "what do you recommend", "Suggest something for this weather", "aaj kya khaun?",
     "abhi kya khana chahiye", "is mausam mein kya khaye", "What's good tonight?", "what suits this weather"],
)
def test_asking_what_suits_the_moment(message):
    assert gate.asks_what_suits_now(message)


@pytest.mark.parametrize(
    "message",
    ["something nice", "kuch khilao yaar", "suggest something", "what should I eat now under 200",
     "what should I eat, I'm allergic to soy", "what do you recommend at Spice House 7", "make it two"],
)
def test_everything_else_still_goes_to_the_model(message):
    assert not gate.asks_what_suits_now(message)
