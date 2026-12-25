"""Restaurants, cart and orders."""

from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.deps import UserId
from app.db.base import unit_of_work
from app.domain import cart, confirmations, orders, search, suggestions
from app.domain.views import CartView, OrderView, PlaceResult, PreviewView, RestaurantView, SearchResult, SuggestionsView

router = APIRouter(prefix="/api", tags=["shop"])


class AddItemIn(BaseModel):
    dish_id: str
    quantity: int = 1
    replace_cart: bool = False


class QuantityIn(BaseModel):
    quantity: int


class PreviewIn(BaseModel):
    max_total: int | None = Field(None, gt=0, le=1_000_000)


class PlaceIn(BaseModel):
    confirmation_id: str = Field(min_length=1, max_length=64)


@router.get("/restaurants", response_model=SearchResult)
def get_restaurants(filters: Annotated[search.SearchFilters, Query()], user_id: UserId):
    with unit_of_work() as db:
        return search.search(db, user_id, filters)


@router.get("/restaurants/{restaurant_id}/menu", response_model=RestaurantView)
def get_menu(restaurant_id: str, user_id: UserId):
    with unit_of_work() as db:
        return search.menu(db, user_id, restaurant_id)


@router.get("/suggestions", response_model=SuggestionsView)
async def get_suggestions(user_id: UserId):
    """Dishes for this time of day and weather."""
    return await suggestions.for_now(user_id)


@router.get("/cart", response_model=CartView)
def get_cart(user_id: UserId):
    with unit_of_work() as db:
        return cart.view(db, user_id)


@router.post("/cart/items", response_model=CartView)
def add_item(body: AddItemIn, user_id: UserId):
    with unit_of_work() as db:
        return cart.add_item(db, user_id, body.dish_id, body.quantity, body.replace_cart)


@router.patch("/cart/items/{dish_id}", response_model=CartView)
def set_quantity(dish_id: str, body: QuantityIn, user_id: UserId):
    with unit_of_work() as db:
        return cart.set_quantity(db, user_id, dish_id, body.quantity)


@router.delete("/cart/items/{dish_id}", response_model=CartView)
def remove_item(dish_id: str, user_id: UserId):
    with unit_of_work() as db:
        return cart.set_quantity(db, user_id, dish_id, 0)


@router.delete("/cart", response_model=CartView)
def clear_cart(user_id: UserId):
    with unit_of_work() as db:
        return cart.clear(db, user_id)


@router.post("/orders/preview", response_model=PreviewView)
def preview_order(user_id: UserId, body: PreviewIn | None = None):
    with unit_of_work() as db:
        return confirmations.preview(db, user_id, body.max_total if body else None)


@router.post("/orders", response_model=PlaceResult)
def place_order(body: PlaceIn, user_id: UserId):
    with unit_of_work() as db:
        return confirmations.place(db, user_id, body.confirmation_id)


@router.get("/orders", response_model=list[OrderView])
def get_orders(user_id: UserId):
    with unit_of_work() as db:
        return orders.history(db, user_id)


@router.get("/orders/{order_id}", response_model=OrderView)
def track_order(order_id: str, user_id: UserId):
    with unit_of_work() as db:
        return orders.track(db, user_id, order_id)


@router.post("/orders/{order_id}/cancel", response_model=OrderView)
def cancel_order(order_id: str, user_id: UserId):
    with unit_of_work() as db:
        return orders.cancel(db, user_id, order_id)
