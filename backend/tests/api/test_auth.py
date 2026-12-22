from app.core import clock
from app.core.config import get_settings
from app.db.base import unit_of_work
from app.db.models import AuthToken, User

ACCOUNT = {
    "email": "Asha@Example.com", "password": "correct horse", "name": "Asha",
    "diet": "jain", "allergens": [], "city": "Pune", "budget": 400,
}


def _login(client, email="asha@example.com", password="correct horse"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def _profile(client, token):
    return client.get("/api/profile", headers={"Authorization": f"Bearer {token}"})


def test_signup_login_logout(client):
    assert client.post("/api/auth/signup", json=ACCOUNT).status_code == 201
    token = _login(client).json()["token"]
    assert _profile(client, token).json()["name"] == "Asha"

    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert _profile(client, token).status_code == 401


def test_secrets_are_stored_hashed(client):
    token = client.post("/api/auth/signup", json=ACCOUNT).json()["token"]
    with unit_of_work() as db:
        assert db.query(User).one().password_hash.startswith("$argon2")
        assert db.query(AuthToken).one().token_hash != token


def test_duplicate_email_and_wrong_credentials(client):
    client.post("/api/auth/signup", json=ACCOUNT)
    assert client.post("/api/auth/signup", json=ACCOUNT).status_code == 409
    assert _login(client, password="wrong password").status_code == 401
    assert _login(client, email="nobody@example.com").status_code == 401


def test_weak_signup_is_rejected(client):
    assert client.post("/api/auth/signup", json=ACCOUNT | {"password": "short"}).status_code == 422
    assert client.post("/api/auth/signup", json=ACCOUNT | {"email": "not-an-email"}).status_code == 422


def test_requests_without_a_good_token(client, make_user):
    for headers in ({}, {"Authorization": "Bearer nonsense"}, {"Authorization": "Basic abc"}):
        response = client.get("/api/cart", headers=headers)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"


def test_token_expires(make_user):
    user = make_user()
    clock.advance(get_settings().token_ttl_days * 86400)
    assert user.get("/api/profile").status_code == 401
