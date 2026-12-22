"""The decisions about a user's words that are too important to leave to the model."""

import re

_PHRASE = (
    r"yes|y|yeah|yep|yup|sure|confirm|confirmed|yes confirm|go ahead|do it|place it|place the order|"
    r"place my order|place order|order it|haan|han|haan ji|ji haan|theek hai|kar do|order kar do|"
    r"हाँ|हां|जी हाँ|जी हां"
)
_AFFIRMATIVE = re.compile(rf"(?:(?:ok|okay) )?(?:{_PHRASE})(?: (?:please|ji|{_PHRASE}))*")


def is_affirmative(message: str) -> bool:
    """True only if the whole message is a plain yes. Anything more goes to the model, unplaced."""
    if "?" in message:
        return False
    words = " ".join(re.sub(r"[.,!;:'\"’\-…👍✅🙂]", " ", message.lower()).split())
    return _AFFIRMATIVE.fullmatch(words) is not None


_AMOUNT = r"(\d{2,6})(?!\d)"
_NOT_A_UNIT = r"(?!\s*(?:min|hour|hr|km|kcal|cal|%))"  # "under 30 minutes" is not a price
_LIMIT = re.compile(
    rf"(?:\b(?:under|below|within|less than|not more than|no more than|max|maximum|up ?to|budget(?: is| of)?)"
    rf"\s*(?:of\s*)?(?:₹|rs\.?|inr)?\s*{_AMOUNT}{_NOT_A_UNIT})"
    rf"|(?:{_AMOUNT}\s*(?:rupees?|rs\.?)?\s*(?:ke andar|se kam|tak\b|or less))",
    re.IGNORECASE,
)
_NO_LIMIT = re.compile(r"\bno (?:price |budget )?limit\b|\bany price\b|\bbudget (?:is )?not an? (?:issue|problem)\b", re.I)


def price_limit(message: str, current: int | None) -> int | None:
    """The limit in force after this message: a new stated amount, lifted, or unchanged."""
    text = re.sub(r"(?<=\d),(?=\d)", "", message)
    if _NO_LIMIT.search(text):
        return None
    amounts = [int(a or b) for a, b in _LIMIT.findall(text)]
    return min(amounts) if amounts else current


_CANCEL = re.compile(r"cancel|don'?t (?:send|deliver)|mat bhej|रद्द|कैंसल", re.IGNORECASE)


_ASKS_FOR_YES = re.compile(r"\b(reply|say|type|send|confirm)\b[^.?!\n]{0,30}\byes\b", re.I)


def asks_for_yes(reply: str) -> bool:
    """Whether the model told the user to say yes, which only means something if a preview exists."""
    return bool(_ASKS_FOR_YES.search(reply.replace("*", "").replace("“", "").replace('"', "")))


_ASKS_TO_SWAP = re.compile(r"\b(swap|replace|instead|milder|cheaper|less spicy|badal\w*)\b", re.I)


def asks_to_swap(message: str) -> bool:
    return bool(_ASKS_TO_SWAP.search(message))


_SWAPPED_OUT = re.compile(r"\b(?:swap|replace)\s+(?:out\s+)?(?:the\s+|my\s+)?([a-z]{3,})", re.I)
_MILDER = re.compile(r"\b(less spicy|milder|not so spicy|kam teekha)\b", re.I)


def swap_choices(message: str, cart: list[dict], dishes: list[dict]) -> list[dict]:
    """The dishes that would satisfy "swap the paneer for something less spicy".

    `cart` and `dishes` carry name and spice_level. What the message does not say is not filtered on.
    """
    named = _SWAPPED_OUT.search(message)
    word = named[1].lower() if named else ""
    out = [line for line in cart if word and word in line["name"].lower()]
    if out:
        dishes = [d for d in dishes if word not in d["name"].lower()]
    if _MILDER.search(message):
        ceiling = max(line["spice_level"] for line in out or cart)
        dishes = [d for d in dishes if d["spice_level"] < ceiling]
    return dishes


def asks_to_cancel(message: str) -> bool:
    return _CANCEL.search(message) is not None
