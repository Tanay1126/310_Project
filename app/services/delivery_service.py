from typing import Any
from datetime import datetime, timezone

from app.auth import hash_password
from app.repositories import driver_repository, delivery_repository, cart_repository
from app.services import cart_service
from app.schemas.driver_schemas import Driver, DriverCreate
from app.schemas.delivery_schemas import Delivery, DeliveryCreate, DeliveryStatusUpdate
from app.schemas.cart_schemas import OrderStatus


class WorkflowError(Exception):
    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


def list_drivers() -> list[Driver]:
    return [
        Driver.model_validate(record)
        for record in driver_repository.list_drivers()
    ]


def create_driver(driver: DriverCreate) -> Driver:
    if driver_repository.get_driver_by_email(driver.email) is not None:
        raise WorkflowError("A driver account with this email already exists", 409)

    credentials: dict[str, Any] = hash_password(driver.password)
    record = driver_repository.create_driver(
        {
            "name": driver.name,
            "email": driver.email,
            "role": "driver",
            "active": True,
            **credentials,
        }
    )
    return Driver.model_validate(record)


def deactivate_driver(driver_id: int) -> None:
    record = driver_repository.get_driver(driver_id)
    if record is None or record["role"] != "driver":
        raise WorkflowError("Driver account not found", 404)
    if not record["active"]:
        return
    driver_repository.deactivate_driver(driver_id)


def select_driver_for_order() -> int:
    active_drivers = [
        driver
        for driver in driver_repository.list_drivers()
        if driver.get("role") == "driver" and driver.get("active", False)
    ]
    if not active_drivers:
        raise WorkflowError("No active drivers are available for this order", 409)

    delivery_counts = {driver["id"]: 0 for driver in active_drivers}
    for delivery in delivery_repository.list_deliveries():
        driver_id = delivery.get("driver_id")
        if driver_id in delivery_counts:
            delivery_counts[driver_id] += 1

    return min(
        active_drivers,
        key=lambda driver: (delivery_counts[driver["id"]], driver["id"]),
    )["id"]


def create_delivery(delivery: DeliveryCreate) -> Delivery:
    order = cart_repository.get_order(delivery.order_id)
    if order is None:
        raise WorkflowError("Associated order not found", 404)
    elif order["status"] in ["delivered", "cancelled"]:
        raise WorkflowError("Cannot create a delivery for a completed or cancelled order", 409)

    if delivery_repository.get_delivery_by_order_id(delivery.order_id) is not None:
        raise WorkflowError("A delivery for this order already exists", 409)

    status = "pending"
    if delivery.driver_id is not None:
        driver = driver_repository.get_driver(delivery.driver_id)
        if driver is None or not driver["active"] or driver["role"] != "driver":
            raise WorkflowError("Driver not found or inactive", 404)
        status = "assigned"

    now = datetime.now(timezone.utc).isoformat()
    record = delivery_repository.create_delivery(
        {
            "order_id": delivery.order_id,
            "driver_id": delivery.driver_id,
            "status": status,
            "created_at": now,
            "updated_at": now,
        }
    )
    return Delivery.model_validate(record)


def assign_driver(delivery_id: int, driver_id: int) -> Delivery:
    delivery = delivery_repository.get_delivery(delivery_id)
    if delivery is None:
        raise WorkflowError("Delivery not found", 404)
    elif delivery["status"] in ["delivered", "cancelled"]:
        raise WorkflowError("Cannot assign a driver to a completed or cancelled delivery", 409)

    driver = driver_repository.get_driver(driver_id)
    if driver is None or driver["role"] != "driver":
        raise WorkflowError("Driver not found", 404)
    elif not driver["active"]:
        raise WorkflowError("Cannot assign an inactive driver", 409)

    status = "assigned" if delivery["status"] == "pending" else delivery["status"]
    updates = {"driver_id": driver_id, "status": status, "updated_at": datetime.now(timezone.utc).isoformat()}
    return Delivery.model_validate(delivery_repository.update_delivery(delivery_id, updates))


def update_delivery_status(
    delivery_id: int,
    update: DeliveryStatusUpdate,
    driver_id: int,
) -> Delivery:
    delivery = delivery_repository.get_delivery(delivery_id)
    if delivery is None:
        raise WorkflowError("Delivery not found", 404)
    elif delivery["status"] in ["delivered", "cancelled"]:
        raise WorkflowError("Cannot update the status of a completed or cancelled delivery", 409)
    elif delivery["driver_id"] is not None and delivery["driver_id"] != driver_id:
        raise WorkflowError("Delivery is not assigned to this driver", 403)
    elif update.status in ["assigned", "picked_up", "in_transit", "delivered"] and delivery["driver_id"] is None:
        raise WorkflowError("Cannot assign a delivery without a driver", 409)

    order = cart_repository.get_order(delivery["order_id"])
    if order is None:
        raise WorkflowError("Associated order not found", 404)
    elif order["status"] in ["delivered", "cancelled"]:
        raise WorkflowError("Cannot update the status of a delivery with a completed or cancelled order", 409)
    
    try:
        match update.status:
            case "picked_up" | "in_transit":
                if order["status"] != OrderStatus.OUT_FOR_DELIVERY.value:
                    cart_service.update_order_status(order["id"], OrderStatus.OUT_FOR_DELIVERY)
            case "delivered":
                cart_service.update_order_status(order["id"], OrderStatus.DELIVERED)
            case "cancelled":
                if order["status"] in [OrderStatus.PLACED.value, OrderStatus.CONFIRMED.value]:
                    cart_service.update_order_status(order["id"], OrderStatus.CANCELLED)
    except cart_service.WorkflowError as e:
        raise WorkflowError(f"Error updating order status: {str(e)}", e.status_code) from e

    updated = {"status": update.status, "updated_at": datetime.now(timezone.utc).isoformat()}
    if update.notes is not None:
        updated["notes"] = update.notes

    return Delivery.model_validate(delivery_repository.update_delivery(delivery_id, updated))