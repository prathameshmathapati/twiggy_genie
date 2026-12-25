"""Tests run against a real PostgreSQL (docker compose up -d), in a separate database."""

import os

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://twiggy:twiggy-local-only@127.0.0.1:5433/twiggy_test"
)
os.environ["DATABASE_URL"] = TEST_URL  # before anything imports the app
os.environ["WEATHER_URL"] = ""  # no test asks the internet
os.environ["AUTH_RATE_LIMIT_PER_MINUTE"] = "100000"  # the limiter has its own test

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, func, select, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.core import clock, ratelimit  # noqa: E402
from app.db.base import engine, unit_of_work  # noqa: E402
from app.db.models import Order  # noqa: E402
from app.domain import accounts  # noqa: E402
from app.main import create_app  # noqa: E402
from scripts.import_dataset import import_dataset  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]

# Known rows of the dataset (restaurant R001, Bengaluru, open)
MYSORE_DOSA = "D0001"  # veg, not jain, ₹343
CHETTINAD_CHICKEN = "D0002"  # nonveg
RAVA_UPMA = "D0003"  # gluten, tree_nut
IDLI_SAMBAR = "D0005"  # veg, jain, no allergens, ₹286
LEMON_RICE = "D0010"  # peanut
CLOSED_RESTAURANT = "R013"  # Bengaluru


def _ensure_database() -> None:
    url = make_url(TEST_URL)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        exists = connection.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database})
        if not exists:
            connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def database():
    _ensure_database()
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")
    import_dataset()


@pytest.fixture(autouse=True)
def clean_state(database):
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
    clock.reset()
    ratelimit.reset()
    yield
    clock.reset()


class User:
    def __init__(self, client: TestClient, token: str):
        self.client = client
        self.token = token
        self.headers = {"Authorization": f"Bearer {token}"}

    @property
    def id(self) -> int:
        with unit_of_work() as db:
            return accounts.authenticate_token(db, self.token)

    def get(self, path, **kwargs):
        return self.client.get(path, headers=self.headers, **kwargs)

    def post(self, path, json=None):
        return self.client.post(path, headers=self.headers, json=json)

    def patch(self, path, json):
        return self.client.patch(path, headers=self.headers, json=json)

    def delete(self, path):
        return self.client.delete(path, headers=self.headers)

    def add(self, dish_id, quantity=1, **extra):
        return self.post("/api/cart/items", {"dish_id": dish_id, "quantity": quantity, **extra})

    def preview(self, **body):
        return self.post("/api/orders/preview", body)

    def place(self, confirmation_id):
        return self.post("/api/orders", {"confirmation_id": confirmation_id})

    def order(self, dish_id=IDLI_SAMBAR, quantity=1) -> dict:
        """Place a small order the normal way and return it."""
        assert self.add(dish_id, quantity).status_code == 200
        confirmation_id = self.preview().json()["confirmation_id"]
        result = self.place(confirmation_id).json()
        assert result["status"] == "placed", result
        return result["order"]


def error_code(response) -> str:
    return response.json()["error"]["code"]


def order_count() -> int:
    with unit_of_work() as db:
        return db.scalar(select(func.count()).select_from(Order))


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def make_user(client):
    def make(diet="nonveg", allergens=(), city="Bengaluru", budget=None) -> User:
        body = {"diet": diet, "allergens": list(allergens), "city": city, "budget": budget}
        response = client.post("/api/eval/token", json=body)
        assert response.status_code == 200, response.text
        return User(client, response.json()["token"])

    return make
