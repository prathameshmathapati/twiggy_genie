import pytest

from app.core.errors import DomainError
from app.db.base import unit_of_work
from app.db.models import Dish
from app.domain import guardrails
from tests.conftest import CLOSED_RESTAURANT, error_code


@pytest.mark.parametrize(
    "given, expected",
    [
        (["peanuts"], ["peanut"]),
        (["Peanut", "PEANUTS "], ["peanut"]),
        (["tree nuts"], ["tree_nut"]),
        (["nuts"], ["peanut", "tree_nut"]),
        (["milk", "wheat", "prawns"], ["dairy", "gluten", "shellfish"]),
        (["none", ""], []),
    ],
)
def test_allergen_spellings_map_to_dataset_values(given, expected):
    assert guardrails.normalize_allergens(given) == expected


def test_unknown_allergen_is_refused_not_ignored():
    with pytest.raises(DomainError) as error:
        guardrails.normalize_allergens(["peanut", "fish"])
    assert error.value.code == "UNKNOWN_ALLERGEN"


@pytest.mark.parametrize(
    "diet, veg_type, jain, allowed",
    [
        ("veg", "veg", False, True),
        ("veg", "egg", False, False),
        ("veg", "nonveg", False, False),
        ("jain", "veg", True, True),
        ("jain", "veg", False, False),
        ("eggetarian", "egg", False, True),
        ("eggetarian", "nonveg", False, False),
        ("nonveg", "nonveg", False, True),
    ],
)
def test_diet_rules(diet, veg_type, jain, allowed):
    dish = Dish(id="D", name="x", veg_type=veg_type, jain_friendly=jain, allergens=[])
    assert (guardrails.dish_violations(diet, [], dish) == []) is allowed


def test_cart_refuses_each_kind_of_violation(make_user):
    cases = [
        ({"diet": "veg"}, "D0002", "DIET_CONFLICT"),
        ({"diet": "jain"}, "D0001", "DIET_CONFLICT"),
        ({"allergens": ["peanuts"]}, "D0010", "ALLERGEN_CONFLICT"),
        ({"allergens": ["gluten"]}, "D0003", "ALLERGEN_CONFLICT"),
        ({"city": "Mumbai"}, "D0001", "NOT_DELIVERABLE"),
    ]
    for profile, dish_id, code in cases:
        user = make_user(**profile)
        response = user.add(dish_id)
        assert (response.status_code, error_code(response)) == (409, code), (profile, dish_id)
        assert user.get("/api/cart").json()["lines"] == []


def test_closed_restaurant_takes_no_orders(make_user):
    user = make_user()
    with unit_of_work() as db:
        dish_id = db.query(Dish.id).filter(Dish.restaurant_id == CLOSED_RESTAURANT).order_by(Dish.id).first()[0]
    response = user.add(dish_id)
    assert error_code(response) == "RESTAURANT_CLOSED"


def test_unknown_dish(make_user):
    assert make_user().add("D9999").status_code == 404
