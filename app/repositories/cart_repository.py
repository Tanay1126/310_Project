from pathlib import Path
from typing import Any

from app.repositories.json_store import read_records, write_records


DATA_DIR = Path(__file__).resolve().parents[2] / "data"
cart_file = DATA_DIR / "carts.json"
order_file = DATA_DIR / "orders.json"


def get_cart(customer_id: int) -> dict[str, Any] | None:
    return next(
        (record for record in read_records(cart_file) if record["customer_id"] == customer_id),
        None,
    )


def save_cart(cart: dict[str, Any]) -> dict[str, Any]:
    carts = read_records(cart_file)
    existing = next(
        (record for record in carts if record["customer_id"] == cart["customer_id"]),
        None,
    )
    if existing is None:
        cart = {
            "id": max((record["id"] for record in carts), default=0) + 1,
            **cart,
        }
        carts.append(cart)
    else:
        cart = {**cart, "id": existing["id"]}
        existing.update(cart)
    write_records(cart_file, carts)
    return cart


def create_order(order: dict[str, Any]) -> dict[str, Any]:
    orders = read_records(order_file)
    order = {
        "id": max((record["id"] for record in orders), default=0) + 1,
        **order,
    }
    orders.append(order)
    write_records(order_file, orders)
    return order


def update_order_status(
    order_id: int, status: str
) -> dict[str, Any] | None:
    orders = read_records(order_file)
    order = next(
        (record for record in orders if record["id"] == order_id),
        None,
    )
    if order is None:
        return None
    order["status"] = status
    write_records(order_file, orders)
    return order


def get_order(order_id: int) -> dict[str, Any] | None:
    return next(
        (record for record in read_records(order_file) if record["id"] == order_id),
        None,
    )


def get_customer_orders(customer_id: int) -> list[dict[str, Any]]:
    return [
        record
        for record in read_records(order_file)
        if record["customer_id"] == customer_id
    ]


def get_orders() -> list[dict[str, Any]]:
    return read_records(order_file)