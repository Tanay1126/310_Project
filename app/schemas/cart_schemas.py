from enum import StrEnum
from datetime import datetime

from pydantic import BaseModel, Field


class OrderStatus(StrEnum):
    PLACED = "placed"
    CONFIRMED = "confirmed"
    PREPARING = "preparing"
    READY = "ready"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class CartItemRequest(BaseModel):
    item_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=99)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=99)


class CartLine(BaseModel):
    item_id: int
    name: str
    unit_price: float
    quantity: int
    line_total: float


class Cart(BaseModel):
    # The cart response exposes calculated totals as well as restaurant ownership.
    id: int
    customer_id: int
    restaurant_id: int | None = None
    items: list[CartLine]
    subtotal: float
    total: float


class Order(BaseModel):
    id: int
    customer_id: int
    restaurant_id: int
    customer_name: str
    restaurant_name: str = ""
    delivery_address: str
    items: list[CartLine]
    subtotal: float
    total: float
    status: OrderStatus = OrderStatus.PLACED
    created_at: datetime | None = None


class OrderStatusUpdate(BaseModel):
    status: OrderStatus