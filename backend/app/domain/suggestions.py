"""What suits this hour and this weather. The dishes still pass every rule in `search`."""

from datetime import datetime, timedelta, timezone

from anyio import to_thread
from sqlalchemy.orm import Session

from app.core import clock, weather as outside
from app.core.weather import Weather
from app.db.base import unit_of_work
from app.domain import accounts, search
from app.domain.views import SuggestedDish, SuggestionsView

INDIA = timezone(timedelta(hours=5, minutes=30))

_LATE = (
    "late night",
    "It's late, so something quick",
    ("Chicken Kathi Roll", "Egg Fried Rice", "Veg Hakka Noodles", "Vada Pav", "Pav Bhaji", "Bhel Puri", "Sprouts Chaat",
     "Idli Sambar", "Fruit Custard"),
)

# (first hour, name, how it reads, dishes that suit it, best first)
_MEALS = (
    (0, *_LATE),
    (5, "breakfast", "Breakfast time", ("Idli Sambar", "Masala Dosa", "Rava Upma", "Medu Vada", "Aloo Paratha", "Mysore Masala Dosa")),
    (11, "lunch", "Lunch time", ("Veg Thali", "Hyderabadi Chicken Biryani", "Veg Dum Biryani", "Chole Bhature", "Lemon Rice", "Prawn Curry", "Jeera Rice", "Quinoa Salad")),
    (16, "evening snack", "Snack time", ("Vada Pav", "Pani Puri", "Bhel Puri", "Pav Bhaji", "Dabeli", "Sprouts Chaat", "Chilli Paneer")),
    (19, "dinner", "Dinner time", ("Butter Chicken", "Paneer Butter Masala", "Dal Makhani", "Kadai Paneer", "Mutton Biryani", "Millet Khichdi", "Veg Dum Biryani", "Rogan Josh")),
    (23, *_LATE),
)
_WEATHER = {
    "rainy": ("raining", ("Pav Bhaji", "Vada Pav", "Veg Manchurian", "Medu Vada")),
    "hot": ("hot", ("Fruit Custard", "Sprouts Chaat", "Quinoa Salad", "Bhel Puri")),
    "cold": ("chilly", ("Dal Makhani", "Rogan Josh", "Idli Sambar", "Gulab Jamun")),
}
_SHOWN = 4


def meal_at(now: datetime) -> tuple[str, str, tuple[str, ...]]:
    hour = now.astimezone(INDIA).hour
    _, name, reads, dishes = next(meal for meal in reversed(_MEALS) if hour >= meal[0])
    return name, reads, dishes


def ideas(now: datetime, weather: Weather | None) -> tuple[str, str, list[str]]:
    """The meal, a one-line reason, and kinds of dish: the meal's, with the weather's mixed in."""
    meal, reads, for_meal = meal_at(now)
    if weather is None:
        return meal, f"{reads}.", list(for_meal)
    if weather.kind not in _WEATHER:
        return meal, f"{reads}, and {weather.celsius}°C outside.", list(for_meal)
    feels, for_weather = _WEATHER[weather.kind]
    mixed = [dish for pair in zip(for_weather, for_meal) for dish in pair] + list(for_meal[len(for_weather):])
    return meal, f"{reads}, and it's {feels} outside ({weather.celsius}°C).", list(dict.fromkeys(mixed))


def _best_of_each(db: Session, user_id: int, kinds: list[str]) -> list[SuggestedDish]:
    """The best rated dish of each kind that this user may eat, in the order of `kinds`."""
    found = search.search(db, user_id, search.SearchFilters(limit=50, dishes_per_restaurant=25), tuple(kinds))
    best: dict[str, SuggestedDish] = {}
    for restaurant in found.restaurants:  # best rated first
        for dish in restaurant.dishes:
            kind = next(kind for kind in kinds if dish.name.startswith(kind))
            if kind not in best or dish.rating > best[kind].dish.rating:
                best[kind] = SuggestedDish(
                    dish=dish, restaurant_id=restaurant.restaurant_id, restaurant_name=restaurant.name
                )
    return [best[kind] for kind in kinds if kind in best][:_SHOWN]


def suggest(db: Session, user_id: int, now: datetime, weather: Weather | None) -> SuggestionsView:
    meal, reason, kinds = ideas(now, weather)
    items = _best_of_each(db, user_id, kinds)
    if not items:  # a strict diet can rule out everything typical of the hour
        items = _best_of_each(db, user_id, [kind for _, _, _, dishes in _MEALS for kind in dishes])
        reason = f"Nothing typical for {meal} fits your diet nearby, but these do."
    return SuggestionsView(meal=meal, reason=reason, items=items)


def _city(user_id: int) -> str:
    with unit_of_work() as db:
        return accounts.profile_view(db, user_id).city


def _suggest_now(user_id: int, weather: Weather | None) -> SuggestionsView:
    with unit_of_work() as db:
        return suggest(db, user_id, clock.now(), weather)


async def for_now(user_id: int) -> SuggestionsView:
    """No database connection is held while the weather is asked for."""
    weather = await outside.current(await to_thread.run_sync(_city, user_id))
    return await to_thread.run_sync(_suggest_now, user_id, weather)
