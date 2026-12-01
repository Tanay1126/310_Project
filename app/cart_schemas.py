from pydantic import BaseModel, Field, field_validator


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
    delivery_address: str
    items: list[CartLine]
    subtotal: float
    total: float
    status: str = "placed"