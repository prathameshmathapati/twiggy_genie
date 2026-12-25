from datetime import datetime, timezone

import anyio
import pytest

from app.core import clock, weather
from app.core.config import get_settings
from app.core.weather import Weather
from app.db.base import unit_of_work
from app.domain import suggestions


def _india(hour, minute=0):
    return datetime(2026, 12, 25, hour, minute, tzinfo=suggestions.INDIA)


@pytest.mark.parametrize(
    "hour, meal",
    [(0, "late night"), (4, "late night"), (5, "breakfast"), (10, "breakfast"), (11, "lunch"), (15, "lunch"),
     (16, "evening snack"), (19, "dinner"), (22, "dinner"), (23, "late night")],
)
def test_the_meal_follows_indian_time(hour, meal):
    assert suggestions.meal_at(_india(hour, 59).astimezone(timezone.utc))[0] == meal


@pytest.mark.parametrize(
    "feels, rain, code, kind",
    [(25, 0, 1, "mild"), (32, 0, 0, "hot"), (18, 0, 3, "cold"), (35, 0.2, 3, "rainy"), (12, 0, 61, "rainy")],
)
def test_reading_the_weather(feels, rain, code, kind):
    current = {"temperature_2m": 24.6, "apparent_temperature": feels, "precipitation": rain, "weather_code": code}
    assert weather.read(current) == Weather(kind, 25)


def test_weather_is_mixed_into_the_meal():
    _, reason, kinds = suggestions.ideas(_india(20), Weather("rainy", 21))
    assert "raining" in reason and "21°C" in reason
    assert kinds[:2] == ["Pav Bhaji", "Butter Chicken"] and len(kinds) == len(set(kinds))
    assert suggestions.ideas(_india(20), None)[1] == "Dinner time."


@pytest.mark.parametrize("kind", [None, "rainy", "hot", "cold", "mild"])
@pytest.mark.parametrize("diet, allergens", [("veg", ["dairy"]), ("jain", []), ("nonveg", ["peanut", "gluten"])])
def test_suggestions_respect_diet_and_allergens(make_user, diet, allergens, kind):
    user = make_user(diet=diet, allergens=allergens, city="Mumbai")
    for hour in (8, 13, 17, 20, 23):
        with unit_of_work() as db:
            result = suggestions.suggest(db, user.id, _india(hour), Weather(kind, 20) if kind else None)
        names = [item.dish.name.split(" (")[0] for item in result.items]
        assert result.items and len(names) == len(set(names))
        for item in result.items:
            assert not set(allergens) & set(item.dish.allergens)
            assert diet == "nonveg" or item.dish.veg_type == "veg"
            assert diet != "jain" or item.dish.jain_friendly


def test_endpoint_works_without_weather_and_needs_a_token(client, make_user):
    body = make_user(city="Pune").get("/api/suggestions").json()
    assert body["items"] and "°C" not in body["reason"]
    assert body["meal"] == suggestions.meal_at(clock.now())[0]
    assert client.get("/api/suggestions").status_code == 401


def test_a_failing_weather_service_is_not_an_error(monkeypatch):
    monkeypatch.setattr(get_settings(), "weather_url", "http://127.0.0.1:9/nothing-listens-here")
    weather.reset()
    assert anyio.run(weather.current, "Delhi") is None
    assert weather.known("Delhi") is None
    weather.reset()


def test_every_city_and_diet_gets_something_at_every_hour(make_user):
    for city in ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"):
        for diet in ("veg", "jain"):
            user = make_user(diet=diet, city=city)
            with unit_of_work() as db:
                for hour in (2, 8, 13, 17, 20):
                    assert suggestions.suggest(db, user.id, _india(hour), None).items, (city, diet, hour)
