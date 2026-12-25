"""What the domain returns. REST serialises these; MCP will use them as output schemas.

Restaurant descriptions are deliberately absent: they are untrusted text that an agent
has no use for.
"""

from datetime import datetime

from pydantic import BaseModel


class AddressView(BaseModel):
    id: int
    label: str
    line1: str
    city: str
    lat: float
    lng: float
    is_default: bool


class ProfileView(BaseModel):
    name: str
    email: str | None
    diet: str
    allergens: list[str]
    default_budget: int | None
    city: str


class DishView(BaseModel):
    dish_id: str
    name: str
    price: int
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    rating: float
    prep_minutes: int
    eta_minutes: int
    eligible: bool = True
    ineligible_reasons: list[str] = []


class RestaurantView(BaseModel):
    restaurant_id: str
    name: str
    city: str
    cuisine: str
    rating: float
    price_band: int
    is_open: bool
    deliverable: bool
    distance_km: float
    eta_minutes: int
    matching_dish_count: int
    dishes: list[DishView]


class SearchResult(BaseModel):
    delivery_city: str
    total_restaurants: int
    restaurants: list[RestaurantView]


class SuggestedDish(BaseModel):
    dish: DishView
    restaurant_id: str
    restaurant_name: str


class SuggestionsView(BaseModel):
    meal: str
    reason: str
    items: list[SuggestedDish]


class CartLine(BaseModel):
    dish_id: str
    name: str
    unit_price: int
    quantity: int
    line_total: int
    veg_type: str
    allergens: list[str]


class CartView(BaseModel):
    restaurant_id: str | None
    restaurant_name: str | None
    lines: list[CartLine]
    item_count: int
    subtotal: int
    eta_minutes: int | None
    default_budget: int | None
    needs_second_confirmation: bool
    second_confirmation_reasons: list[str]
    problems: list[str]  # why this cart could not be ordered right now


class PreviewView(BaseModel):
    confirmation_id: str
    expires_at: datetime
    restaurant_id: str
    restaurant_name: str
    lines: list[CartLine]
    total: int
    eta_minutes: int
    delivery_address: AddressView
    needs_second_confirmation: bool
    second_confirmation_reasons: list[str]
    next_step: str = "Show this order to the user. Call place_order only after they explicitly agree."


class OrderLine(BaseModel):
    dish_id: str
    name: str
    unit_price: int
    quantity: int


class StatusEvent(BaseModel):
    status: str
    at: datetime


class OrderView(BaseModel):
    order_id: str
    restaurant_id: str
    restaurant_name: str
    status: str
    lines: list[OrderLine]
    total: int
    eta_minutes: int
    placed_at: datetime
    history: list[StatusEvent]
    can_cancel: bool
    delivery_city: str


class PlaceResult(BaseModel):
    status: str  # "placed" or "needs_reconfirmation"
    message: str
    order: OrderView | None = None
    confirmation_id: str | None = None
    total: int
    expires_at: datetime | None = None


class PreferenceView(BaseModel):
    id: int
    note: str
