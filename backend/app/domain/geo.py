"""Cities, distances and delivery ETA."""

import math

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import DomainError
from app.db.models import Address, Restaurant

CITIES = ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune")
_CITY_ALIASES = {c.lower(): c for c in CITIES} | {
    "bangalore": "Bengaluru",
    "bombay": "Mumbai",
    "new delhi": "Delhi",
    "madras": "Chennai",
}
MAX_KM_FROM_CITY_CENTRE = 40


def normalize_city(value: str) -> str:
    city = _CITY_ALIASES.get(value.strip().lower())
    if city is None:
        raise DomainError("UNKNOWN_CITY", f"Twiggy delivers in: {', '.join(CITIES)}.", status=422)
    return city


def city_centre(db: Session, city: str) -> tuple[float, float]:
    lat, lng = db.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(Restaurant.city == city)
    ).one()
    if lat is None:
        raise DomainError("NO_RESTAURANTS", f"No restaurant data is loaded for {city}.", status=503)
    return float(lat), float(lng)


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = math.sin(d_lat / 2) ** 2 + (
        math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lng / 2) ** 2
    )
    return 2 * 6371 * math.asin(math.sqrt(a))


def travel_minutes(restaurant: Restaurant, address: Address) -> float:
    settings = get_settings()
    km = distance_km(restaurant.lat, restaurant.lng, address.lat, address.lng)
    return km * settings.road_factor / settings.speed_kmh * 60


def eta_minutes(prep_minutes: int, restaurant: Restaurant, address: Address) -> int:
    """Preparation time plus travel time, rounded up."""
    return math.ceil(prep_minutes + travel_minutes(restaurant, address))
