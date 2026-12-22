"""The signed-in user's profile and addresses."""

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from app.api.deps import UserId
from app.db.base import unit_of_work
from app.domain import accounts, preferences
from app.domain.views import AddressView, PreferenceView, ProfileView

router = APIRouter(prefix="/api", tags=["account"])


class ProfileUpdate(BaseModel):
    name: str | None = Field(None, max_length=100)
    diet: str | None = None
    allergens: list[str] | None = Field(None, max_length=20)
    default_budget: int | None = Field(None, gt=0, le=1_000_000)


class AddressIn(BaseModel):
    city: str
    label: str = Field("Home", max_length=50)
    line1: str = Field(min_length=1, max_length=200)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    make_default: bool = False


@router.get("/profile", response_model=ProfileView)
def get_profile(user_id: UserId):
    with unit_of_work() as db:
        return accounts.profile_view(db, user_id)


@router.patch("/profile", response_model=ProfileView)
def patch_profile(body: ProfileUpdate, user_id: UserId):
    with unit_of_work() as db:
        return accounts.update_profile(db, user_id, body.model_dump(exclude_unset=True))


@router.get("/addresses", response_model=list[AddressView])
def get_addresses(user_id: UserId):
    with unit_of_work() as db:
        return accounts.list_addresses(db, user_id)


@router.post("/addresses", response_model=AddressView, status_code=201)
def post_address(body: AddressIn, user_id: UserId):
    with unit_of_work() as db:
        return accounts.add_address(db, user_id, **body.model_dump())


@router.post("/addresses/{address_id}/default", response_model=AddressView)
def make_default(address_id: int, user_id: UserId):
    with unit_of_work() as db:
        return accounts.set_default_address(db, user_id, address_id)


@router.get("/preferences", response_model=list[PreferenceView])
def get_preferences(user_id: UserId):
    with unit_of_work() as db:
        return preferences.list_notes(db, user_id)


@router.delete("/preferences/{preference_id}", status_code=204)
def delete_preference(preference_id: int, user_id: UserId) -> Response:
    with unit_of_work() as db:
        preferences.forget(db, user_id, preference_id)
    return Response(status_code=204)
