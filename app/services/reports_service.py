from decimal import Decimal, ROUND_HALF_UP
from typing import Any

try:
    from app.schemas.cart_schemas import OrderStatus
except ModuleNotFoundError as error:
    if error.name != "app.schemas":
        raise
    from app.cart_schemas import OrderStatus
from app.repositories import cart_repository, restaurant_repository
from app.report_schemas import (
    MenuItemPopularity,
    ReportSummary,
    RestaurantRevenue,
)


def _money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def get_report_summary() -> ReportSummary:
    orders = cart_repository.get_orders()
    restaurants = {
        restaurant["id"]: restaurant["name"]
        for restaurant in restaurant_repository.read_restaurants()
    }

    revenue_by_restaurant: dict[int, Decimal] = {}
    ordered_items: dict[int, dict[str, Any]] = {}
    order_counts = {status.value: 0 for status in OrderStatus}

    for order in orders:
        status = OrderStatus(order.get("status", OrderStatus.PLACED.value))
        order_counts[status.value] += 1

        if status != OrderStatus.CANCELLED:
            for item in order["items"]:
                item_id = item["item_id"]
                if item_id not in ordered_items:
                    ordered_items[item_id] = {
                        "name": item["name"],
                        "quantity_ordered": 0,
                    }
                ordered_items[item_id]["quantity_ordered"] += item["quantity"]

        if status == OrderStatus.DELIVERED:
            restaurant_id = order["restaurant_id"]
            revenue_by_restaurant[restaurant_id] = (
                revenue_by_restaurant.get(restaurant_id, Decimal("0.00"))
                + Decimal(str(order["total"]))
            )

    revenue_rows = [
        RestaurantRevenue(
            restaurant_id=restaurant_id,
            restaurant_name=restaurants.get(
                restaurant_id, f"Restaurant {restaurant_id}"
            ),
            revenue=_money(revenue),
        )
        for restaurant_id, revenue in sorted(revenue_by_restaurant.items())
    ]
    item_rows = [
        MenuItemPopularity(
            item_id=item_id,
            name=item["name"],
            quantity_ordered=item["quantity_ordered"],
        )
        for item_id, item in sorted(
            ordered_items.items(),
            key=lambda entry: (-entry[1]["quantity_ordered"], entry[0]),
        )
    ]

    return ReportSummary(
        revenue_by_restaurant=revenue_rows,
        most_ordered_items=item_rows,
        order_counts_by_status=order_counts,
    )
