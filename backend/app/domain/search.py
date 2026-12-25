"""Restaurant search and menus, always relative to the signed-in user."""

import math
from collections import defaultdict

from pydantic import BaseModel, Field
from sqlalchemy import Row, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.db.models import Address, Dish, Restaurant
from app.domain import accounts, geo, guardrails
from app.domain.views import DishView, RestaurantView, SearchResult


class SearchFilters(BaseModel):
    cuisine: str | None = None
    query: str | None = Field(None, description="Words found together in a dish, restaurant or cuisine name")
    dish_name: str | None = Field(None, description="Words in the dish's own name, whatever the restaurant is called")
    veg_type: str | None = Field(None, pattern="^(veg|egg|nonveg)$")
    jain_only: bool = False
    min_price: int | None = Field(None, ge=0)
    max_price: int | None = Field(None, ge=0, description="Per dish, in rupees")
    min_rating: float | None = Field(None, ge=0, le=5, description="Restaurant rating")
    max_eta_minutes: int | None = Field(None, ge=0)
    min_spice: int | None = Field(None, ge=0, le=5)
    max_spice: int | None = Field(None, ge=0, le=5)
    exclude_allergens: list[str] = Field(default_factory=list, description="On top of the profile's")
    limit: int = Field(10, ge=1, le=50)
    dishes_per_restaurant: int = Field(5, ge=1, le=25)


# Plain columns, not Dish objects: a search reads hundreds of dishes to show a few.
_DISH_COLUMNS = (
    Dish.id, Dish.restaurant_id, Dish.name, Dish.price, Dish.veg_type, Dish.jain_friendly, Dish.spice_level,
    Dish.allergens, Dish.rating, Dish.prep_minutes,
)


def _dish_view(dish: Dish | Row, travel: float, reasons: list[str]) -> DishView:
    return DishView(
        dish_id=dish.id,
        name=dish.name,
        price=dish.price,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=dish.allergens,
        rating=dish.rating,
        prep_minutes=dish.prep_minutes,
        eta_minutes=math.ceil(dish.prep_minutes + travel),
        eligible=not reasons,
        ineligible_reasons=reasons,
    )


def _restaurant_view(
    restaurant: Restaurant, address: Address, dishes: list[DishView], matching: int, eta: int
) -> RestaurantView:
    return RestaurantView(
        restaurant_id=restaurant.id,
        name=restaurant.name,
        city=restaurant.city,
        cuisine=restaurant.cuisine,
        rating=restaurant.rating,
        price_band=restaurant.price_band,
        is_open=restaurant.is_open,
        deliverable=restaurant.city == address.city,
        distance_km=round(geo.distance_km(restaurant.lat, restaurant.lng, address.lat, address.lng), 1),
        eta_minutes=eta,
        matching_dish_count=matching,
        dishes=dishes,
    )


# Words that say when or how one eats, not what. No dish is named "dinner", so matching them finds nothing.
_FILLER = frozenset(
    "breakfast brunch lunch dinner supper snack snacks meal meals food dish dishes "
    "something some any good nice best tasty".split()
)
_SPICY = frozenset(("spicy", "teekha", "tikha"))
_SPICY_FROM = 3


def _stem(word: str) -> str:
    """Enough of a word to find it in a name whether either is singular or plural."""
    if len(word) > 5 and word.endswith("ies"):
        return word[:-3]
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _stems(text: str) -> list[str]:
    return [_stem(word) for word in text.lower().split()]


def _has_words(text: str, words: list[str]) -> bool:
    lowered = text.lower()
    return all(word in lowered for word in words)


def _understand(filters: SearchFilters) -> tuple[SearchFilters, list[str]]:
    """Assistants put filters into the query ("spicy paneer"). Turn those words into the filters they mean."""
    words, implied = [], {}
    for word in (filters.query or "").lower().replace(",", " ").split():
        if word in _SPICY:
            if filters.min_spice is None and filters.max_spice is None:
                implied["min_spice"] = _SPICY_FROM
        elif word == "vegetarian":
            implied["veg_type"] = filters.veg_type or "veg"
        elif word == "jain":
            implied["jain_only"] = True
        elif word not in _FILLER:
            words.append(_stem(word))
    return filters.model_copy(update=implied), words


def _left_to_match(restaurant: Restaurant, words: list[str]) -> list[str]:
    """The words a dish must still answer, once the query has named its restaurant or cuisine."""
    if _has_words(restaurant.name, words) or _has_words(restaurant.cuisine, words):
        return []
    # Only a whole name counts, or "masala dosa" would match any masala at "Dosa Cafe".
    for name in (_stems(restaurant.name), _stems(restaurant.cuisine)):
        if set(name) <= set(words):
            return [word for word in words if word not in name]
    return words


def search(
    db: Session, user_id: int, filters: SearchFilters, kinds: tuple[str, ...] = ()
) -> SearchResult:
    """Open restaurants in the delivery city, holding only dishes this user may eat.

    `kinds` keeps only dishes whose name starts with one of them.
    """
    profile, address = accounts.context(db, user_id)
    allergens = sorted(set(profile.allergens) | set(guardrails.normalize_allergens(filters.exclude_allergens)))
    filters, words = _understand(filters)
    dish_words = _stems(filters.dish_name or "")

    places = select(Restaurant).where(Restaurant.city == address.city, Restaurant.is_open)
    if filters.cuisine:
        places = places.where(func.lower(Restaurant.cuisine) == filters.cuisine.strip().lower())
    if filters.min_rating is not None:
        places = places.where(Restaurant.rating >= filters.min_rating)
    restaurants = {restaurant.id: restaurant for restaurant in db.scalars(places)}
    wanted = {key: _left_to_match(restaurant, words) + dish_words for key, restaurant in restaurants.items()}
    travel = {key: geo.travel_minutes(restaurant, address) for key, restaurant in restaurants.items()}

    statement = (
        select(*_DISH_COLUMNS)
        .where(Dish.restaurant_id.in_(restaurants))
        .order_by(Dish.rating.desc(), Dish.price, Dish.id)
    )
    conditions = [
        (filters.veg_type, lambda v: Dish.veg_type == v),
        (filters.min_price, lambda v: Dish.price >= v),
        (filters.max_price, lambda v: Dish.price <= v),
        (filters.min_spice, lambda v: Dish.spice_level >= v),
        (filters.max_spice, lambda v: Dish.spice_level <= v),
    ]
    for value, condition in conditions:
        if value is not None:
            statement = statement.where(condition(value))
    if kinds:
        statement = statement.where(or_(*(Dish.name.startswith(kind, autoescape=True) for kind in kinds)))
    if filters.jain_only:
        statement = statement.where(Dish.jain_friendly, Dish.veg_type == "veg")

    matches: dict[str, list[Row]] = defaultdict(list)
    for dish in db.execute(statement):
        place = dish.restaurant_id
        if (
            _has_words(dish.name, wanted[place])
            and not guardrails.dish_violations(profile.diet, allergens, dish)
            and (
                filters.max_eta_minutes is None
                or math.ceil(dish.prep_minutes + travel[place]) <= filters.max_eta_minutes
            )
        ):
            matches[place].append(dish)

    eta = {key: math.ceil(min(d.prep_minutes for d in dishes) + travel[key]) for key, dishes in matches.items()}
    ranked = sorted(matches, key=lambda key: (-restaurants[key].rating, eta[key], key))
    found = [
        _restaurant_view(
            restaurants[key],
            address,
            [_dish_view(dish, travel[key], []) for dish in matches[key][: filters.dishes_per_restaurant]],
            len(matches[key]),
            eta[key],
        )
        for key in ranked[: filters.limit]
    ]
    return SearchResult(delivery_city=address.city, total_restaurants=len(ranked), restaurants=found)


def menu(db: Session, user_id: int, restaurant_id: str) -> RestaurantView:
    """The whole menu, with each dish this user must avoid marked and explained."""
    profile, address = accounts.context(db, user_id)
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise not_found("RESTAURANT_NOT_FOUND", f"No restaurant {restaurant_id}.")
    travel = geo.travel_minutes(restaurant, address)
    dishes = [
        _dish_view(
            dish,
            travel,
            [v.message for v in guardrails.dish_violations(profile.diet, profile.allergens, dish)],
        )
        for dish in db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id))
    ]
    eta = min((d.eta_minutes for d in dishes), default=0)
    return _restaurant_view(restaurant, address, dishes, len(dishes), eta)
