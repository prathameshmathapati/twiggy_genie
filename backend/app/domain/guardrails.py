"""The rules no caller can talk their way past. REST and MCP both go through here."""

from dataclasses import asdict, dataclass

from app.core.errors import DomainError
from app.db.models import Dish, Restaurant

ALLERGENS = ("dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut")
DIETS = ("veg", "jain", "eggetarian", "nonveg")

_ALLERGEN_ALIASES: dict[str, tuple[str, ...]] = {
    alias: targets
    for targets, aliases in [
        (("peanut",), "peanut peanuts groundnut groundnuts moongphali mungfali moongfali"),
        (("tree_nut",), "tree_nut tree_nuts treenut treenuts cashew cashews almond almonds pistachio pistachios walnut walnuts kaju badam"),
        (("peanut", "tree_nut"), "nut nuts"),
        (("dairy",), "dairy milk lactose doodh"),
        (("gluten",), "gluten wheat gehu gehun"),
        (("soy",), "soy soya soybean soybeans"),
        (("egg",), "egg eggs anda ande"),
        (("shellfish",), "shellfish shell_fish prawn prawns shrimp shrimps crab crabs seafood jheenga jhinga"),
    ]
    for alias in aliases.split()
}

_DIET_ALIASES = {
    "veg": "veg", "vegetarian": "veg",
    "jain": "jain",
    "eggetarian": "eggetarian",
    "nonveg": "nonveg", "non_veg": "nonveg", "non_vegetarian": "nonveg",
}

_DIET_VEG_TYPES = {
    "veg": {"veg"},
    "jain": {"veg"},
    "eggetarian": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"},
}


def _key(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def normalize_allergens(values: list[str]) -> list[str]:
    """Map what people type to the dataset's values. Unknown input is refused, never dropped."""
    result: set[str] = set()
    unknown: list[str] = []
    for value in values:
        key = _key(value)
        if key in ("", "none"):
            continue
        if key in _ALLERGEN_ALIASES:
            result.update(_ALLERGEN_ALIASES[key])
        else:
            unknown.append(value)
    if unknown:
        raise DomainError(
            "UNKNOWN_ALLERGEN",
            f"Cannot protect against {', '.join(unknown)}. Supported allergens: {', '.join(ALLERGENS)}.",
            status=422,
        )
    return sorted(result)


def normalize_diet(value: str) -> str:
    diet = _DIET_ALIASES.get(_key(value))
    if diet is None:
        raise DomainError("UNKNOWN_DIET", f"Diet must be one of: {', '.join(DIETS)}.", status=422)
    return diet


@dataclass(frozen=True)
class Violation:
    code: str
    message: str
    dish_id: str | None = None


def dish_violations(diet: str, allergens: list[str], dish: Dish) -> list[Violation]:
    """Reasons this person must not eat this dish."""
    found: list[Violation] = []
    hits = sorted(set(allergens) & set(dish.allergens))
    if hits:
        found.append(Violation("ALLERGEN_CONFLICT", f"{dish.name} contains {', '.join(hits)}.", dish.id))
    if dish.veg_type not in _DIET_VEG_TYPES[diet] or (diet == "jain" and not dish.jain_friendly):
        found.append(Violation("DIET_CONFLICT", f"{dish.name} is not allowed on a {diet} diet.", dish.id))
    return found


def restaurant_violations(restaurant: Restaurant, delivery_city: str) -> list[Violation]:
    """Reasons this restaurant cannot take this person's order."""
    found: list[Violation] = []
    if not restaurant.is_open:
        found.append(Violation("RESTAURANT_CLOSED", f"{restaurant.name} is closed and cannot take orders."))
    if restaurant.city != delivery_city:
        found.append(
            Violation(
                "NOT_DELIVERABLE",
                f"{restaurant.name} is in {restaurant.city}; your delivery address is in {delivery_city}.",
            )
        )
    return found


def enforce(violations: list[Violation]) -> None:
    if violations:
        raise DomainError(
            violations[0].code,
            " ".join(v.message for v in violations),
            status=409,
            details={"violations": [asdict(v) for v in violations]},
        )
