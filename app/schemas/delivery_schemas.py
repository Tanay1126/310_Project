from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

DeliveryStatus = Literal[
    "pending",
    "assigned",
    "picked_up",
    "in_transit",
    "delivered",
    "cancelled",
]

class DeliveryCreate(BaseModel):
    order_id: int
    driver_id: int | None = None

class DeliveryAssign(BaseModel):
    driver_id: int

class DeliveryStatusUpdate(BaseModel):
    status: DeliveryStatus
    notes: str | None = Field(default=None, max_length=500)

class Delivery(BaseModel):
    id: int
    order_id: int
    driver_id: int | None = None
    status: DeliveryStatus
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class CustomerDeliveryProgress(BaseModel):
    order_id: int
    status: DeliveryStatus
    updated_at: datetime
