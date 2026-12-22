"""Order schemas."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.cart import CartResponse


OrderStatus = Literal[
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
    "CANCELLED",
]


class PreviewResponse(BaseModel):
    confirmation_id: uuid.UUID
    expires_at: datetime

    cart: CartResponse

    requires_second_confirmation: bool


class PlaceOrderRequest(BaseModel):
    confirmation_id: uuid.UUID


class OrderItemResponse(BaseModel):
    dish_id: str
    dish_name: str

    quantity: int
    price: float
    line_total: float

    veg_type: str
    jain_friendly: bool
    allergens: list[str]


class OrderEvent(BaseModel):
    status: OrderStatus
    timestamp: datetime


class OrderResponse(BaseModel):
    order_id: uuid.UUID

    restaurant_id: str
    restaurant_name: str

    status: OrderStatus

    items: list[OrderItemResponse]

    total: float
    total_paise: int

    city: str
    address: str | None

    eta_minutes: int

    placed_at: datetime
    estimated_delivery_at: datetime

    timeline: list[OrderEvent]


class PlacementResponse(BaseModel):
    status: Literal[
        "PLACED",
        "SECOND_CONFIRMATION_REQUIRED",
    ]

    message: str

    order_id: uuid.UUID | None = None
    order: OrderResponse | None = None

    confirmation_id: uuid.UUID | None = None
    expires_at: datetime | None = None

    total: float