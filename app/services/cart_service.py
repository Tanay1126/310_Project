from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from datetime import datetime, timezone

from app.repositories import cart_repository, delivery_repository
from app.schemas.delivery_schemas import CustomerDeliveryProgress, DeliveryCreate
from app.services import delivery_service
from app.schemas.cart_schemas import(
    Cart,
    CartLine,
    Order,
    OrderStatus,
)
from app.services.menu_service import get_menu_item_context
from app.schemas.customer_schemas import Customer
from app.services.restaurant_service import get_restaurant

class WorkflowError(Exception):
    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


_ORDER_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PLACED: {OrderStatus.CONFIRMED, OrderStatus.CANCELLED},
    OrderStatus.CONFIRMED: {OrderStatus.PREPARING, OrderStatus.CANCELLED},
    OrderStatus.PREPARING: {OrderStatus.READY},
    OrderStatus.READY: {OrderStatus.OUT_FOR_DELIVERY},
    OrderStatus.OUT_FOR_DELIVERY: {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}


def _get_or_create_cart(customer_id: int) -> dict[str, Any]:
    # Customers receive an empty cart automatically on their first cart operation.
    cart = cart_repository.get_cart(customer_id)
    if cart is not None:
        return cart
    return cart_repository.save_cart(
        {"customer_id": customer_id, "restaurant_id": None, "items": []}
    )


def _money(value: float) -> float:
    # Round every monetary calculation consistently to two decimal places.
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def get_cart(customer_id: int) -> Cart:
    # Rebuild cart lines from current menu records rather than cached prices.
    cart = _get_or_create_cart(customer_id)
    lines: list[CartLine] = []
    for entry in cart["items"]:
        context = get_menu_item_context(entry["item_id"])
        if context is None:
            raise WorkflowError("A cart item no longer exists", 409)
        item, _ = context
        unit_price = _money(item.price)
        lines.append(
            CartLine(
                item_id=item.id,
                name=item.name,
                unit_price=unit_price,
                quantity=entry["quantity"],
                line_total=_money(unit_price * entry["quantity"]),
            )
        )
    subtotal = _money(sum(line.line_total for line in lines))
    return Cart(
        id=cart["id"],
        customer_id=customer_id,
        restaurant_id=cart["restaurant_id"],
        items=lines,
        subtotal=subtotal,
        total=subtotal,
    )


def add_cart_item(customer_id: int, item_id: int, quantity: int) -> Cart:
    # Validate menu availability and restaurant ownership before changing the cart.
    context = get_menu_item_context(item_id)
    if context is None:
        raise WorkflowError("Menu item not found", 404)
    item, restaurant_id = context
    if not item.active or not item.available:
        raise WorkflowError("Menu item is unavailable", 409)
    cart = _get_or_create_cart(customer_id)
    if cart["items"] and cart["restaurant_id"] != restaurant_id:
        raise WorkflowError("A cart can contain items from only one restaurant", 409)
    existing = next(
        (entry for entry in cart["items"] if entry["item_id"] == item_id),
        None,
    )
    # Merge the quantity into an existing line instead of duplicating it.
    if existing is not None:
        if existing["quantity"] + quantity > 99:
            raise WorkflowError("Item quantity cannot exceed 99", 422)
        existing["quantity"] += quantity
    else:
        cart["items"].append({"item_id": item_id, "quantity": quantity})
    cart["restaurant_id"] = restaurant_id
    cart_repository.save_cart(cart)
    return get_cart(customer_id)


def update_cart_item(customer_id: int, item_id: int, quantity: int) -> Cart:
    cart = _get_or_create_cart(customer_id)
    entry = next(
        (item for item in cart["items"] if item["item_id"] == item_id),
        None,
    )
    if entry is None:
        raise WorkflowError("Cart item not found", 404)
    entry["quantity"] = quantity
    cart_repository.save_cart(cart)
    return get_cart(customer_id)


def remove_cart_item(customer_id: int, item_id: int) -> Cart:
    # Clearing the final item also releases the cart's restaurant restriction.
    cart = _get_or_create_cart(customer_id)
    remaining = [entry for entry in cart["items"] if entry["item_id"] != item_id]
    if len(remaining) == len(cart["items"]):
        raise WorkflowError("Cart item not found", 404)
    cart["items"] = remaining
    if not remaining:
        cart["restaurant_id"] = None
    cart_repository.save_cart(cart)
    return get_cart(customer_id)


def clear_cart(customer_id: int) -> Cart:
    cart = _get_or_create_cart(customer_id)
    cart["items"] = []
    cart["restaurant_id"] = None
    cart_repository.save_cart(cart)
    return get_cart(customer_id)


def checkout(customer: Customer) -> Order:
    # Revalidate the cart and current menu before persisting an order snapshot.
    cart = _get_or_create_cart(customer.id)
    if not cart["items"]:
        raise WorkflowError("Cannot check out an empty cart", 409)
    if not customer.active:
        raise WorkflowError("Inactive customers cannot check out", 403)

    restaurant = get_restaurant(cart["restaurant_id"])
    if restaurant is None:
        raise WorkflowError("The restaurant is no longer available", 409)

    lines: list[CartLine] = []
    for entry in cart["items"]:
        context = get_menu_item_context(entry["item_id"])
        if context is None:
            raise WorkflowError("A cart item no longer exists", 409)
        item, restaurant_id = context
        if restaurant_id != cart["restaurant_id"]:
            raise WorkflowError("Cart contains an item from another restaurant", 409)
        if not item.active or not item.available:
            raise WorkflowError(f"{item.name} is no longer available", 409)
        unit_price = _money(item.price)
        lines.append(
            CartLine(
                item_id=item.id,
                name=item.name,
                unit_price=unit_price,
                quantity=entry["quantity"],
                line_total=_money(unit_price * entry["quantity"]),
            )
        )
    subtotal = _money(sum(line.line_total for line in lines))
    try:
        driver_id = delivery_service.select_driver_for_order()
    except delivery_service.WorkflowError as error:
        raise WorkflowError(str(error), error.status_code) from error

    # Persist a snapshot of names, prices and timestamp before clearing the customer's cart.
    order_record = cart_repository.create_order(
        {
            "customer_id": customer.id,
            "restaurant_id": restaurant.id,
            "customer_name": customer.name,
            "restaurant_name": restaurant.name,
            "delivery_address": customer.delivery_address,
            "items": [line.model_dump() for line in lines],
            "subtotal": subtotal,
            "total": subtotal,
            "status": OrderStatus.PLACED.value,
            "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
    )
    try:
        delivery_service.create_delivery(
            DeliveryCreate(order_id=order_record["id"], driver_id=driver_id)
        )
    except delivery_service.WorkflowError as error:
        raise WorkflowError(str(error), error.status_code) from error

    cart["items"] = []
    cart["restaurant_id"] = None
    cart_repository.save_cart(cart)
    return Order.model_validate(order_record)


def get_order_for_customer(customer_id: int, order_id: int) -> Order:
    order = cart_repository.get_order(order_id)
    if order is None or order["customer_id"] != customer_id:
        raise WorkflowError("Order not found", 404)
    return Order.model_validate(order)


def get_customer_delivery_progress(
    customer_id: int, order_id: int
) -> CustomerDeliveryProgress:
    order = cart_repository.get_order(order_id)
    if order is None or order["customer_id"] != customer_id:
        raise WorkflowError("Order not found", 404)

    delivery = delivery_repository.get_delivery_by_order_id(order_id)
    if delivery is None:
        raise WorkflowError("Delivery progress not found", 404)
    return CustomerDeliveryProgress.model_validate(
        {
            "order_id": delivery["order_id"],
            "status": delivery["status"],
            "updated_at": delivery["updated_at"],
        }
    )


def _transition_order(order: dict[str, Any], new_status: OrderStatus) -> Order:
    try:
        current_status = OrderStatus(order["status"])
    except (KeyError, ValueError) as error:
        raise WorkflowError("Order has an invalid stored status", 409) from error
    if new_status not in _ORDER_TRANSITIONS[current_status]:
        raise WorkflowError(
            f"Cannot change order status from {current_status.value} to {new_status.value}",
            409,
        )
    updated_order = cart_repository.update_order_status(order["id"], new_status.value)
    if updated_order is None:
        raise WorkflowError("Order not found", 404)
    return Order.model_validate(updated_order)


def update_order_status(order_id: int, new_status: OrderStatus) -> Order:
    order = cart_repository.get_order(order_id)
    if order is None:
        raise WorkflowError("Order not found", 404)
    return _transition_order(order, new_status)


def get_order(order_id: int) -> Order:
    order = cart_repository.get_order(order_id)
    if order is None:
        raise WorkflowError("Order not found", 404)
    return Order.model_validate(order)


def list_orders() -> list[Order]:
    return [Order.model_validate(order) for order in cart_repository.get_orders()]


def cancel_customer_order(customer_id: int, order_id: int) -> Order:
    order = cart_repository.get_order(order_id)
    if order is None or order["customer_id"] != customer_id:
        raise WorkflowError("Order not found", 404)
    return _transition_order(order, OrderStatus.CANCELLED)


def list_customer_orders(customer_id: int) -> list[Order]:
    return [
        Order.model_validate(order)
        for order in cart_repository.get_customer_orders(customer_id)
    ]
