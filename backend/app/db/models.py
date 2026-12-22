from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

Timestamp = DateTime(timezone=True)


def _user_fk(**kwargs) -> Mapped[int]:
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"), **kwargs)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    is_eval: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(Timestamp)


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = _user_fk(index=True)
    created_at: Mapped[datetime] = mapped_column(Timestamp)
    expires_at: Mapped[datetime] = mapped_column(Timestamp)
    revoked_at: Mapped[datetime | None] = mapped_column(Timestamp)


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint("diet IN ('veg','jain','eggetarian','nonveg')", name="diet"),
        CheckConstraint("default_budget IS NULL OR default_budget > 0", name="budget"),
    )

    user_id: Mapped[int] = _user_fk(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), default="")
    diet: Mapped[str] = mapped_column(String(12))
    allergens: Mapped[list[str]] = mapped_column(ARRAY(String(20)))
    default_budget: Mapped[int | None]


class Address(Base):
    __tablename__ = "addresses"
    __table_args__ = (
        Index("uq_addresses_one_default", "user_id", unique=True, postgresql_where=text("is_default")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = _user_fk(index=True)
    label: Mapped[str] = mapped_column(String(50))
    line1: Mapped[str] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(30))
    lat: Mapped[float]
    lng: Mapped[float]
    is_default: Mapped[bool]


class Conversation(Base):
    """A Genie chat. `messages` is replayed to the model exactly as stored."""

    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_id: Mapped[int] = _user_fk(index=True)
    system: Mapped[str]  # fixed when the chat starts, so the replayed history stays valid
    messages: Mapped[list] = mapped_column(JSONB)
    state: Mapped[dict] = mapped_column(JSONB)  # pending confirmation and stated price limit
    created_at: Mapped[datetime] = mapped_column(Timestamp)


class Preference(Base):
    __tablename__ = "preferences"
    __table_args__ = (UniqueConstraint("user_id", "note"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = _user_fk(index=True)
    note: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(Timestamp)


class Restaurant(Base):
    __tablename__ = "restaurants"
    __table_args__ = (Index("ix_restaurants_city_cuisine", "city", "cuisine"),)

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    city: Mapped[str] = mapped_column(String(30))
    cuisine: Mapped[str] = mapped_column(String(50))
    description: Mapped[str]  # untrusted text: never sent to an agent
    lat: Mapped[float]
    lng: Mapped[float]
    rating: Mapped[float]
    open_hours: Mapped[str] = mapped_column(String(20))
    is_open: Mapped[bool]
    price_band: Mapped[int]


class Dish(Base):
    __tablename__ = "dishes"
    __table_args__ = (
        CheckConstraint("veg_type IN ('veg','egg','nonveg')", name="veg_type"),
        CheckConstraint("price > 0", name="price"),
        CheckConstraint("spice_level BETWEEN 0 AND 5", name="spice_level"),
    )

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    veg_type: Mapped[str] = mapped_column(String(10))
    jain_friendly: Mapped[bool]
    spice_level: Mapped[int]
    allergens: Mapped[list[str]] = mapped_column(ARRAY(String(20)))
    price: Mapped[int]
    prep_minutes: Mapped[int]
    rating: Mapped[float]


class Cart(Base):
    __tablename__ = "carts"

    user_id: Mapped[int] = _user_fk(primary_key=True)
    restaurant_id: Mapped[str | None] = mapped_column(ForeignKey("restaurants.id"))
    version: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(Timestamp)


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="quantity"),)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("carts.user_id", ondelete="CASCADE"), primary_key=True
    )
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    quantity: Mapped[int]


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = _user_fk(index=True)
    cart_version: Mapped[int]
    snapshot_hash: Mapped[str] = mapped_column(String(64))
    total: Mapped[int]
    max_total: Mapped[int | None]
    stage: Mapped[int]  # 2 means the user was asked again for a high-value order
    created_at: Mapped[datetime] = mapped_column(Timestamp)
    expires_at: Mapped[datetime] = mapped_column(Timestamp)
    used_at: Mapped[datetime | None] = mapped_column(Timestamp)
    revoked_at: Mapped[datetime | None] = mapped_column(Timestamp)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED','CANCELLED')",
            name="status",
        ),
        UniqueConstraint("confirmation_id"),  # one confirmation can never create two orders
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = _user_fk(index=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"))
    confirmation_id: Mapped[str] = mapped_column(ForeignKey("order_confirmations.id"))
    status: Mapped[str] = mapped_column(String(20))
    total: Mapped[int]
    eta_minutes: Mapped[int]
    delivery_address: Mapped[dict] = mapped_column(JSONB)
    placed_at: Mapped[datetime] = mapped_column(Timestamp)


class OrderItem(Base):
    __tablename__ = "order_items"

    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    name: Mapped[str] = mapped_column(String(150))  # snapshot: menus may change later
    unit_price: Mapped[int]
    quantity: Mapped[int]


class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"

    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), primary_key=True)
    at: Mapped[datetime] = mapped_column(Timestamp)
