"""Users, tokens, profiles and addresses."""

from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock, security
from app.core.config import get_settings
from app.core.errors import DomainError, not_found
from app.db.models import Address, AuthToken, Profile, User
from app.domain import geo, guardrails
from app.domain.views import AddressView, ProfileView


def create_user(
    db: Session,
    *,
    diet: str,
    allergens: list[str],
    city: str,
    budget: int | None,
    email: str | None = None,
    password: str | None = None,
    name: str = "",
    is_eval: bool = False,
) -> User:
    # Validate everything before the first write.
    diet = guardrails.normalize_diet(diet)
    allergens = guardrails.normalize_allergens(allergens)
    city = geo.normalize_city(city)

    user = User(
        email=email.strip().lower() if email else None,
        password_hash=security.hash_password(password) if password else None,
        is_eval=is_eval,
        created_at=clock.now(),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        raise DomainError("EMAIL_TAKEN", "An account with this email already exists.", status=409) from exc

    db.add(Profile(user_id=user.id, name=name, diet=diet, allergens=allergens, default_budget=budget))
    add_address(db, user.id, city=city, label="Home", line1=f"Central {city}", make_default=True)
    return user


def issue_token(db: Session, user_id: int) -> str:
    token = security.new_token()
    now = clock.now()
    db.add(
        AuthToken(
            token_hash=security.hash_token(token),
            user_id=user_id,
            created_at=now,
            expires_at=now + timedelta(days=get_settings().token_ttl_days),
        )
    )
    db.flush()
    return token


def authenticate_token(db: Session, token: str) -> int | None:
    """The only way any request learns which user it is acting for."""
    row = db.get(AuthToken, security.hash_token(token))
    if row is None or row.revoked_at is not None or row.expires_at <= clock.now():
        return None
    return row.user_id


def revoke_token(db: Session, token: str) -> None:
    db.execute(
        update(AuthToken).where(AuthToken.token_hash == security.hash_token(token)).values(revoked_at=clock.now())
    )


def login(db: Session, email: str, password: str) -> str:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if not security.verify_password(user.password_hash if user else None, password):
        raise DomainError("INVALID_CREDENTIALS", "Email or password is wrong.", status=401)
    return issue_token(db, user.id)


def context(db: Session, user_id: int) -> tuple[Profile, Address]:
    """The profile and delivery address that every commerce rule is judged against."""
    profile = db.get(Profile, user_id)
    address = db.scalar(select(Address).where(Address.user_id == user_id, Address.is_default))
    if profile is None or address is None:
        raise not_found("PROFILE_NOT_FOUND", "This account has no profile.")
    return profile, address


def profile_view(db: Session, user_id: int) -> ProfileView:
    profile, address = context(db, user_id)
    return ProfileView(
        name=profile.name,
        email=db.get(User, user_id).email,
        diet=profile.diet,
        allergens=profile.allergens,
        default_budget=profile.default_budget,
        city=address.city,
    )


def update_profile(db: Session, user_id: int, changes: dict) -> ProfileView:
    """`changes` holds only the fields the caller sent, so a budget can be cleared with null."""
    profile, _ = context(db, user_id)
    if changes.get("name") is not None:
        profile.name = changes["name"]
    if changes.get("diet") is not None:
        profile.diet = guardrails.normalize_diet(changes["diet"])
    if changes.get("allergens") is not None:
        profile.allergens = guardrails.normalize_allergens(changes["allergens"])
    if "default_budget" in changes:
        profile.default_budget = changes["default_budget"]
    db.flush()
    return profile_view(db, user_id)


_STRICTNESS = {"nonveg": 0, "eggetarian": 1, "veg": 2, "jain": 3}


def restrict_profile(db: Session, user_id: int, allergens: list[str], diet: str | None) -> ProfileView:
    """Add allergens or make the diet stricter. Never removes a restriction: only the user can."""
    profile, _ = context(db, user_id)
    added = guardrails.normalize_allergens(allergens)
    if diet is not None:
        diet = guardrails.normalize_diet(diet)
        if _STRICTNESS[diet] < _STRICTNESS[profile.diet]:
            raise DomainError(
                "CANNOT_RELAX", "Only the user can relax their diet, from the profile page.", status=409
            )
        profile.diet = diet
    profile.allergens = guardrails.normalize_allergens([*profile.allergens, *added])
    db.flush()
    return profile_view(db, user_id)


def add_stated_restrictions(db: Session, user_id: int, allergens: list[str], diet: str | None) -> dict | None:
    """Tighten the profile with what the user said. Returns what was new, or None if nothing was."""
    profile, _ = context(db, user_id)
    added = sorted(set(guardrails.normalize_allergens(allergens)) - set(profile.allergens))
    if diet is not None:
        diet = guardrails.normalize_diet(diet)
        if _STRICTNESS[diet] <= _STRICTNESS[profile.diet]:
            diet = None
    if not added and diet is None:
        return None
    restrict_profile(db, user_id, added, diet)
    return {"allergens": added, "diet": diet}


def _address_view(address: Address) -> AddressView:
    return AddressView.model_validate(address, from_attributes=True)


def list_addresses(db: Session, user_id: int) -> list[AddressView]:
    rows = db.scalars(select(Address).where(Address.user_id == user_id).order_by(Address.id))
    return [_address_view(a) for a in rows]


def add_address(
    db: Session,
    user_id: int,
    *,
    city: str,
    label: str,
    line1: str,
    lat: float | None = None,
    lng: float | None = None,
    make_default: bool = False,
) -> AddressView:
    city = geo.normalize_city(city)
    centre = geo.city_centre(db, city)
    if lat is None or lng is None:
        lat, lng = centre
    elif geo.distance_km(lat, lng, *centre) > geo.MAX_KM_FROM_CITY_CENTRE:
        raise DomainError("ADDRESS_OUTSIDE_CITY", f"Those coordinates are not in {city}.", status=422)
    if make_default:
        _clear_default(db, user_id)
    address = Address(
        user_id=user_id, label=label, line1=line1, city=city, lat=lat, lng=lng, is_default=make_default
    )
    db.add(address)
    db.flush()
    return _address_view(address)


def _clear_default(db: Session, user_id: int) -> None:
    db.execute(update(Address).where(Address.user_id == user_id, Address.is_default).values(is_default=False))


def set_default_address(db: Session, user_id: int, address_id: int) -> AddressView:
    address = db.get(Address, address_id)
    if address is None or address.user_id != user_id:
        raise not_found("ADDRESS_NOT_FOUND", "No such address.")
    _clear_default(db, user_id)
    address.is_default = True
    db.flush()
    return _address_view(address)
