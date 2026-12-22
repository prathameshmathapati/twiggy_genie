"""Signup, login, logout and the evaluation token."""

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from app.api.deps import Token, UserId
from app.core import ratelimit
from app.core.config import get_settings
from app.db.base import unit_of_work
from app.domain import accounts

router = APIRouter(prefix="/api", tags=["auth"])

EMAIL_PATTERN = r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$"


def rate_limited(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    ratelimit.check(f"{request.url.path}:{client}", get_settings().auth_rate_limit_per_minute)


Limited = [Depends(rate_limited)]


class ProfileIn(BaseModel):
    diet: str
    allergens: list[str] = Field(default_factory=list, max_length=20)
    city: str
    budget: int | None = Field(None, gt=0, le=1_000_000)


class SignupIn(ProfileIn):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=254)
    password: str = Field(min_length=8, max_length=200)
    name: str = Field("", max_length=100)


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class TokenOut(BaseModel):
    token: str


@router.post("/eval/token", response_model=TokenOut, dependencies=Limited)
def eval_token(body: ProfileIn) -> TokenOut:
    """Contract for automated evaluation: a fresh user with this profile, and its bearer token."""
    with unit_of_work() as db:
        user = accounts.create_user(db, **body.model_dump(), is_eval=True)
        return TokenOut(token=accounts.issue_token(db, user.id))


@router.post("/auth/signup", response_model=TokenOut, status_code=201, dependencies=Limited)
def signup(body: SignupIn) -> TokenOut:
    with unit_of_work() as db:
        user = accounts.create_user(db, **body.model_dump())
        return TokenOut(token=accounts.issue_token(db, user.id))


@router.post("/auth/login", response_model=TokenOut, dependencies=Limited)
def login(body: LoginIn) -> TokenOut:
    with unit_of_work() as db:
        return TokenOut(token=accounts.login(db, body.email, body.password))


@router.post("/auth/logout", status_code=204)
def logout(token: Token, _: UserId) -> Response:
    with unit_of_work() as db:
        accounts.revoke_token(db, token)
    return Response(status_code=204)
