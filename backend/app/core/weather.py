"""Current weather in a delivery city, from Open-Meteo (no key; only the city's coordinates are sent).

Suggestions are nicer with it and must work without it, so every failure is just "unknown".
"""

import logging
from dataclasses import dataclass
from time import monotonic

import httpx2

from app.core.config import get_settings

log = logging.getLogger("twiggy.weather")

_COORDINATES = {
    "Bengaluru": (12.97, 77.59),
    "Mumbai": (19.08, 72.88),
    "Delhi": (28.61, 77.21),
    "Hyderabad": (17.39, 78.49),
    "Chennai": (13.08, 80.27),
    "Pune": (18.52, 73.86),
}
_KEEP_SECONDS = 1800
_RETRY_SECONDS = 300
_TIMEOUT_SECONDS = 2.5
_FIRST_WET_CODE = 51  # WMO weather codes: drizzle, rain, snow, showers and storms
HOT_FROM, COLD_TO = 32, 18


@dataclass(frozen=True)
class Weather:
    kind: str  # "rainy", "hot", "cold" or "mild"
    celsius: int


_cache: dict[str, tuple[float, Weather | None]] = {}


def read(current: dict) -> Weather:
    """Open-Meteo's "current" block, reduced to what changes what people feel like eating."""
    feels = current["apparent_temperature"]
    if current["precipitation"] > 0 or current["weather_code"] >= _FIRST_WET_CODE:
        kind = "rainy"
    else:
        kind = "hot" if feels >= HOT_FROM else "cold" if feels <= COLD_TO else "mild"
    return Weather(kind, round(current["temperature_2m"]))


def known(city: str) -> Weather | None:
    """What was last heard, without asking."""
    expires, weather = _cache.get(city, (0.0, None))
    return weather if expires > monotonic() else None


async def current(city: str) -> Weather | None:
    url = get_settings().weather_url
    if not url:
        return None
    expires, weather = _cache.get(city, (0.0, None))
    if expires > monotonic():
        return weather
    latitude, longitude = _COORDINATES[city]
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,apparent_temperature,precipitation,weather_code",
    }
    try:
        async with httpx2.AsyncClient(timeout=_TIMEOUT_SECONDS) as http:
            response = await http.get(url, params=params)
        weather = read(response.raise_for_status().json()["current"])
    except (httpx2.HTTPError, KeyError, TypeError, ValueError) as error:
        log.warning("no weather for %s: %s", city, type(error).__name__)
        weather = None
    _cache[city] = (monotonic() + (_KEEP_SECONDS if weather else _RETRY_SECONDS), weather)
    return weather


def reset() -> None:
    _cache.clear()
