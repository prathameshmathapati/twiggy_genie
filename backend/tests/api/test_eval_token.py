import pytest


def _token(client, **body):
    return client.post("/api/eval/token", json=body)


def test_contract_example(client):
    response = _token(client, diet="veg", allergens=["peanuts"], city="Bengaluru", budget=500)
    assert response.status_code == 200
    assert list(response.json()) == ["token"]

    headers = {"Authorization": f"Bearer {response.json()['token']}"}
    profile = client.get("/api/profile", headers=headers).json()
    assert profile == {
        "name": "", "email": None, "diet": "veg", "allergens": ["peanut"],
        "default_budget": 500, "city": "Bengaluru",
    }


def test_every_call_creates_a_fresh_user(make_user):
    first, second = make_user(), make_user()
    assert first.token != second.token and first.id != second.id


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
def test_all_diets_and_optional_fields(client, diet):
    assert _token(client, diet=diet, city="bangalore").status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {"diet": "keto", "city": "Pune"},
        {"diet": "veg", "city": "Kolkata"},
        {"diet": "veg", "city": "Pune", "allergens": ["fish"]},
        {"diet": "veg", "city": "Pune", "budget": -1},
        {"city": "Pune"},
    ],
)
def test_bad_profiles_are_rejected(client, body):
    assert client.post("/api/eval/token", json=body).status_code == 422
