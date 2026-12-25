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
_CURRENCY = r"(?:₹|rs\b\.?|inr\b|rupees?\b|rupaye\b)"
# A number followed by one of these counts time, distance or people, not money.
_UNITS = (
    r"(?:mins?|minutes?|hours?|hrs?|km|kms|kcal|cals?|calories|%|people|persons?|pax|guests?|friends|"
    r"members|colleagues|of us|log|logon|pieces?|pcs|plates?|items?|dishes|servings?|portions?|boxes|"
    r"packets?|stars?|rating)(?![a-z])"
)
_NOT_A_UNIT = rf"(?!\s*(?:(?:-|–|to)\s*\d+\s*)?{_UNITS})"  # "under 30-40 minutes" is not a price
_LIMIT = re.compile(
    rf"(?:\b(?:under|below|within|less than|not more than|no more than|max|maximum|up ?to|budget(?: is| of)?)"
    rf"\s*(?:of\s*)?(?P<mark>{_CURRENCY})?\s*(?P<first>\d{{2,6}})(?!\d){_NOT_A_UNIT})"
    rf"|(?:(?P<hmark>{_CURRENCY})?\s*(?<!\d)(?P<second>\d{{2,6}})(?!\d)\s*(?P<tail>{_CURRENCY})?"
    rf"\s*(?:ke andar|se kam|tak\b|or less))",
    re.IGNORECASE,
)
# No dish costs less than this, so a smaller number without a currency is counting something else.
_SMALLEST_BARE_LIMIT = 50
_NO_LIMIT = re.compile(r"\bno (?:price |budget )?limit\b|\bany price\b|\bbudget (?:is )?not an? (?:issue|problem)\b", re.I)


def price_limit(message: str, current: int | None) -> int | None:
    """The limit in force after this message: a new stated amount, lifted, or unchanged."""
    text = re.sub(r"(?<=\d),(?=\d)", "", message)
    if _NO_LIMIT.search(text):
        return None
    amounts = []
    for found in _LIMIT.finditer(text):
        amount = int(found["first"] or found["second"])
        if amount >= _SMALLEST_BARE_LIMIT or found["mark"] or found["hmark"] or found["tail"]:
            amounts.append(amount)
    return min(amounts) if amounts else current


# Allergies and diets said in the chat are saved by code, not left to the model to notice. These
# read the common English and Hinglish phrasings; the model still has its tool for the rest.
# Every word here is one that guardrails.normalize_allergens accepts.
_ALLERGEN = (
    r"\b(?:tree[ -]?nuts?|peanuts?|groundnuts?|cashews?|almonds?|pistachios?|walnuts?|nuts?|dairy|milk|"
    r"lactose|gluten|wheat|soybeans?|soya|soy|eggs?|shell[ -]?fish|prawns?|shrimps?|crabs?|seafood)\b"
)
# What may follow "no egg" for it to be about eggs, and not about an egg roll.
_ENDS = (
    r"(?=\s*(?:$|[.,;:!?)\n]|(?:and|or|aur|please|pls|plz|in|at|for|i|im|i'm|but|so|thanks|if|with|also|too|"
    r"either|kuch|hai|hain|products?|items?|ingredients?|stuff)\b))"
)
_SEP = r"(?:\s*,\s*|\s*&\s*|\s+(?:and|or|aur)\s+)"
_ANY = rf"{_ALLERGEN}(?:{_SEP}{_ALLERGEN})*"
_ENDING = rf"{_ALLERGEN}{_ENDS}(?:{_SEP}{_ALLERGEN}{_ENDS})*"
_STATED = [
    re.compile(pattern, re.I)
    for pattern in (
        rf"\b(?:allerg(?:ic|y) (?:to|of)|intoleran(?:t|ce) (?:to|of)|can(?:'?t|not| not) eat)\s+"
        rf"(?P<list>{_ALLERGEN}(?:{_SEP}{_ALLERGEN}{_ENDS})*)",
        rf"(?P<list>{_ANY})[ -](?:allerg(?:y|ies|ic)|intoleran(?:ce|t)|free)\b",
        rf"(?P<list>{_ANY})\s+(?:se|ki|ka)\s+allerg(?:y|ic)\b",
        rf"\b(?:no|without|avoid|bina)\s+(?P<list>{_ENDING})",
    )
]
_NEGATED_BEFORE = re.compile(r"(?:\b(?:not|never|no longer|no|have no)|n't(?: have)?)(?: (?:an?|any))?\s*$", re.I)
_NEGATED_AFTER = re.compile(r"^\s*(?:nahi|nahin)\b", re.I)


def stated_allergens(message: str) -> list[str]:
    """Allergen words the user says they must avoid, as typed."""
    text = message.replace("’", "'")
    found: list[str] = []
    for pattern in _STATED:
        for match in pattern.finditer(text):
            if _NEGATED_BEFORE.search(text[: match.start()]) or _NEGATED_AFTER.search(text[match.end() :]):
                continue
            found += re.findall(_ALLERGEN, match["list"], re.I)
    return list(dict.fromkeys(word.lower() for word in found))


_DIET = r"(?P<diet>vegetarian|veg|jain|eggetarian)\b"
_STATED_DIET = [
    re.compile(pattern, re.I)
    for pattern in (
        rf"\b(?:i am|i'm|im|we are|we're|i eat only|i only eat)\s+(?:(?:a|strictly|pure)\s+)*{_DIET}",
        r"\bi eat (?P<diet>jain)\b",
        rf"\b(?:main|mai|hum)\s+(?:pure\s+)?{_DIET}\s+(?:hoon|hun|hu|hain|khata|khati|khate)\b",
    )
]


def stated_diet(message: str) -> str | None:
    """The diet the user says is theirs. "A veg biryani" is an order, not a statement about them."""
    text = message.replace("’", "'")
    for pattern in _STATED_DIET:
        if match := pattern.search(text):
            return match["diet"].lower()
    return None


_CANCEL = re.compile(r"cancel|don'?t (?:send|deliver)|mat bhej|रद्द|कैंसल", re.IGNORECASE)


_ASKS_FOR_YES = re.compile(
    r"\b(reply|say|type|send|confirm)\b[^.?!\n]{0,30}\byes\b|\bconfirm\b[^.?!\n]{0,20}\bto place\b", re.I
)

_DECLINE = re.compile(r"(?:no )?don't place it|no|not now|nahi|mat karo")


def is_plain_no(message: str) -> bool:
    """A whole-message no to a preview: nothing for a model to do."""
    words = " ".join(re.sub(r"[.,!]", " ", message.lower().replace("’", "'")).split())
    return _DECLINE.fullmatch(words) is not None


# The whole message: a request to see the order, with nothing in it for a model to decide.
_CHECKOUT = re.compile(
    r"show me a preview of what is in my cart so i can order it|"
    r"(?:please )?(?:check ?out|preview)(?: (?:my |the )?(?:cart|order))?(?: please)?"
)


def asks_to_check_out(message: str) -> bool:
    words = " ".join(re.sub(r"[.,!]", " ", message.lower()).split())
    return _CHECKOUT.fullmatch(words) is not None


def asks_for_yes(reply: str) -> bool:
    """Whether the model told the user to say yes, which only means something if a preview exists."""
    return bool(_ASKS_FOR_YES.search(reply.replace("*", "").replace("“", "").replace('"', "")))


_QUOTED_YES = re.compile(r"\*\*yes\*\*|[“\"'‘]yes[”\"'’]", re.I)


def is_request_for_yes(sentence: str) -> bool:
    """A line of the model's that the app's own question makes a repeat, in any language."""
    return asks_for_yes(sentence) or bool(_QUOTED_YES.search(sentence))


_DEVANAGARI = re.compile(r"[\u0900-\u097f]")
_HINGLISH = re.compile(
    r"\b(?:hai|hain|hoon|chahiye|kuch|khana|khilao|mujhe|mera|meri|karo|kar do|dijiye|chahta|chahti|wala|wali|"
    r"nahi|nahin|aur|ke andar|se kam|teekha|meetha|bhej|bhejo|mangao|manga|accha|acha|theek|kya|kitna|abhi|"
    r"bhookh|bhook|jaldi|haan)\b",
    re.I,
)


def reply_language(message: str) -> str:
    """Decided by code, because a small model drifts into Hindi on an English request."""
    if _DEVANAGARI.search(message):
        return "Hindi in Devanagari script"
    return "Hinglish in Latin letters" if _HINGLISH.search(message) else "English"


_PROMISES_TO_ADD = re.compile(r"\b(?:let me|i['’]?ll|i will|i['’]?m going to) (?:now |go ahead and )?add\b", re.I)


_OFFER = re.compile(r"\b(?:if|let me know|tell me|once you|which)\b", re.I)


def promises_to_add(reply: str) -> bool:
    """A flat "let me add it", not an offer such as "tell me which and I'll add it"."""
    return any(
        _PROMISES_TO_ADD.search(s) and not _OFFER.search(s) for s in re.split(r"(?<=[.!?])\s+|\n", reply)
    )


_PRICE = re.compile(r"₹\s?(\d[\d,]*)")


def unverified_prices(reply: str, seen: str) -> list[str]:
    """Rupee amounts in a reply that appear nowhere in what the model was told: a sign of an invented dish."""
    known = set(re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d)", "", seen)))
    quoted = [amount.replace(",", "").rstrip(",") for amount in _PRICE.findall(reply)]
    return list(dict.fromkeys(amount for amount in quoted if amount not in known))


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
