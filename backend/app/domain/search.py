"""Restaurant search and menus, always relative to the signed-in user."""

from itertools import groupby

from pydantic import BaseModel, Field
from sqlalchemy import func, select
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


def _dish_view(dish: Dish, restaurant: Restaurant, address: Address, reasons: list[str]) -> DishView:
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
        eta_minutes=geo.eta_minutes(dish.prep_minutes, restaurant, address),
        eligible=not reasons,
        ineligible_reasons=reasons,
    )


def _restaurant_view(
    restaurant: Restaurant, address: Address, dishes: list[DishView], shown: int, eta: int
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
        matching_dish_count=len(dishes),
        dishes=dishes[:shown],
    )


# Words that say when or that one eats, not what. No dish is named "dinner", so matching them finds nothing.
_MEAL_WORDS = frozenset("breakfast brunch lunch dinner supper snack snacks meal meals food dish dishes".split())


def _has_words(text: str, words: list[str]) -> bool:
    lowered = text.lower()
    return all(word in lowered for word in words)


def search(db: Session, user_id: int, filters: SearchFilters) -> SearchResult:
    """Open restaurants in the delivery city, holding only dishes this user may eat."""
    profile, address = accounts.context(db, user_id)
    allergens = sorted(set(profile.allergens) | set(guardrails.normalize_allergens(filters.exclude_allergens)))

    statement = (
        select(Restaurant, Dish)
        .join(Dish, Dish.restaurant_id == Restaurant.id)
        .where(Restaurant.city == address.city, Restaurant.is_open)
        .order_by(Restaurant.id, Dish.rating.desc(), Dish.price, Dish.id)
    )
    if filters.cuisine:
        statement = statement.where(func.lower(Restaurant.cuisine) == filters.cuisine.strip().lower())
    conditions = [
        (filters.min_rating, lambda v: Restaurant.rating >= v),
        (filters.veg_type, lambda v: Dish.veg_type == v),
        (filters.min_price, lambda v: Dish.price >= v),
        (filters.max_price, lambda v: Dish.price <= v),
        (filters.min_spice, lambda v: Dish.spice_level >= v),
        (filters.max_spice, lambda v: Dish.spice_level <= v),
    ]
    for value, condition in conditions:
        if value is not None:
            statement = statement.where(condition(value))
    if filters.jain_only:
        statement = statement.where(Dish.jain_friendly, Dish.veg_type == "veg")

    words = [word for word in (filters.query or "").lower().split() if word not in _MEAL_WORDS]
    dish_words = (filters.dish_name or "").lower().split()
    found: list[RestaurantView] = []
    for restaurant, rows in groupby(db.execute(statement), key=lambda row: row[0]):
        # All words must sit in one field, or "masala dosa" would match any masala at "Dosa Cafe".
        whole_restaurant = _has_words(restaurant.name, words) or _has_words(restaurant.cuisine, words)
        dishes = []
        for _, dish in rows:
            if not (whole_restaurant or _has_words(dish.name, words)) or not _has_words(dish.name, dish_words):
                continue
            if guardrails.dish_violations(profile.diet, allergens, dish):
                continue
            view = _dish_view(dish, restaurant, address, [])
            if filters.max_eta_minutes is None or view.eta_minutes <= filters.max_eta_minutes:
                dishes.append(view)
        if dishes:
            eta = min(d.eta_minutes for d in dishes)
            found.append(_restaurant_view(restaurant, address, dishes, filters.dishes_per_restaurant, eta))

    found.sort(key=lambda r: (-r.rating, r.eta_minutes, r.restaurant_id))
    return SearchResult(delivery_city=address.city, total_restaurants=len(found), restaurants=found[: filters.limit])


def menu(db: Session, user_id: int, restaurant_id: str) -> RestaurantView:
    """The whole menu, with each dish this user must avoid marked and explained."""
    profile, address = accounts.context(db, user_id)
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise not_found("RESTAURANT_NOT_FOUND", f"No restaurant {restaurant_id}.")
    dishes = [
        _dish_view(
            dish,
            restaurant,
            address,
            [v.message for v in guardrails.dish_violations(profile.diet, profile.allergens, dish)],
        )
        for dish in db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id))
    ]
    eta = min((d.eta_minutes for d in dishes), default=0)
    return _restaurant_view(restaurant, address, dishes, len(dishes), eta)
