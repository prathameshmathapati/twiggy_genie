import math

import pytest

from app.db.models import Address, Restaurant
from app.domain import geo
from tests.conftest import IDLI_SAMBAR, MYSORE_DOSA


def test_distance_of_one_degree_of_latitude():
    assert geo.distance_km(12.0, 77.0, 13.0, 77.0) == pytest.approx(111.19, abs=0.1)


def test_eta_is_preparation_plus_travel():
    restaurant = Restaurant(lat=12.0, lng=77.0)
    at_the_door = Address(lat=12.0, lng=77.0)
    away = Address(lat=12.09, lng=77.0)  # about 10 km
    travel = geo.distance_km(12.0, 77.0, 12.09, 77.0) * 1.3 / 25 * 60
    assert geo.eta_minutes(20, restaurant, at_the_door) == 20
    assert geo.eta_minutes(20, restaurant, away) == math.ceil(20 + travel)


def test_cart_eta_uses_the_slowest_dish(make_user):
    user = make_user()
    fast = user.add(MYSORE_DOSA).json()["eta_minutes"]  # 10 minutes to cook
    both = user.add(IDLI_SAMBAR).json()["eta_minutes"]  # 30 minutes to cook
    assert both - fast == 20
