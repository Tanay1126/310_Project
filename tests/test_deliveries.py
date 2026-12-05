import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.auth import hash_password
from app.main import app
from app.repositories import cart_repository, delivery_repository, driver_repository


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


@pytest.fixture()
def isolated_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    drivers_file = tmp_path / "driver.json"
    deliveries_file = tmp_path / "deliveries.json"
    orders_file = tmp_path / "orders.json"
    carts_file = tmp_path / "carts.json"

    active_creds = hash_password("DriverPass123!")
    inactive_creds = hash_password("InactivePass123!")
    second_driver_creds = hash_password("SecondDriverPass123!")
    _write_json(
        drivers_file,
        [
            {
                "id": 1,
                "name": "Alice Driver",
                "email": "alice@example.com",
                "role": "driver",
                "active": True,
                **active_creds,
            },
            {
                "id": 2,
                "name": "Bob Inactive",
                "email": "bob@example.com",
                "role": "driver",
                "active": False,
                **inactive_creds,
            },
            {
                "id": 3,
                "name": "Charlie Driver",
                "email": "charlie@example.com",
                "role": "driver",
                "active": True,
                **second_driver_creds,
            },
        ],
    )
    _write_json(deliveries_file, [])
    _write_json(carts_file, [])

    _write_json(
        orders_file,
        [
            {
                "id": 101,
                "customer_id": 10,
                "restaurant_id": 1,
                "customer_name": "Jane Customer",
                "delivery_address": "123 Main St",
                "items": [],
                "subtotal": 25.0,
                "total": 25.0,
                "status": "ready",
            },
            {
                "id": 102,
                "customer_id": 10,
                "restaurant_id": 1,
                "customer_name": "Jane Customer",
                "delivery_address": "456 Oak Ave",
                "items": [],
                "subtotal": 18.0,
                "total": 18.0,
                "status": "placed",
            },
            {
                "id": 103,
                "customer_id": 10,
                "restaurant_id": 1,
                "customer_name": "Jane Customer",
                "delivery_address": "789 Pine Rd",
                "items": [],
                "subtotal": 30.0,
                "total": 30.0,
                "status": "delivered",
            },
        ],
    )

    monkeypatch.setattr(driver_repository, "driver_file", drivers_file)
    monkeypatch.setattr(delivery_repository, "delivery_file", deliveries_file)

    if hasattr(cart_repository, "order_file"):
        monkeypatch.setattr(cart_repository, "order_file", orders_file)
    elif hasattr(cart_repository, "orders_file"):
        monkeypatch.setattr(cart_repository, "orders_file", orders_file)

    if hasattr(cart_repository, "cart_file"):
        monkeypatch.setattr(cart_repository, "cart_file", carts_file)
    elif hasattr(cart_repository, "carts_file"):
        monkeypatch.setattr(cart_repository, "carts_file", carts_file)

    return {
        "drivers": drivers_file,
        "deliveries": deliveries_file,
        "orders": orders_file,
    }


@pytest.fixture()
def client(isolated_data: dict[str, Path]) -> TestClient:
    return TestClient(app)


@pytest.fixture()
def driver_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/drivers/login",
        json={"email": "alice@example.com", "password": "DriverPass123!"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_deliveries_require_authentication(client: TestClient) -> None:
    response = client.get("/deliveries")
    assert response.status_code == 401


def test_inactive_driver_cannot_login(client: TestClient) -> None:
    response = client.post(
        "/drivers/login",
        json={"email": "bob@example.com", "password": "InactivePass123!"},
    )
    assert response.status_code == 401


def test_create_unassigned_delivery(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    response = client.post(
        "/deliveries",
        json={"order_id": 101},
        headers=driver_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["order_id"] == 101
    assert data["driver_id"] is None
    assert data["status"] == "pending"


def test_create_delivery_with_active_driver_sets_assigned(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    response = client.post(
        "/deliveries",
        json={"order_id": 101, "driver_id": 1},
        headers=driver_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["driver_id"] == 1
    assert data["status"] == "assigned"


def test_create_delivery_rejects_duplicate_order(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    first = client.post("/deliveries", json={"order_id": 101}, headers=driver_headers)
    assert first.status_code == 201

    duplicate = client.post("/deliveries", json={"order_id": 101}, headers=driver_headers)
    assert duplicate.status_code == 409


def test_create_delivery_rejects_missing_or_completed_order(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    missing = client.post("/deliveries", json={"order_id": 999}, headers=driver_headers)
    assert missing.status_code == 404

    completed = client.post("/deliveries", json={"order_id": 103}, headers=driver_headers)
    assert completed.status_code == 409


def test_create_delivery_rejects_inactive_driver(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    response = client.post(
        "/deliveries",
        json={"order_id": 101, "driver_id": 2},
        headers=driver_headers,
    )
    assert response.status_code == 404


def test_assign_driver_and_read_my_deliveries(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    created = client.post("/deliveries", json={"order_id": 101}, headers=driver_headers)
    delivery_id = created.json()["id"]

    assigned = client.patch(
        f"/deliveries/{delivery_id}/assign/1",
        headers=driver_headers,
    )
    assert assigned.status_code == 200
    assert assigned.json()["driver_id"] == 1
    assert assigned.json()["status"] == "assigned"

    my_deliveries = client.get("/deliveries/me", headers=driver_headers)
    assert my_deliveries.status_code == 200
    assert len(my_deliveries.json()) == 1
    assert my_deliveries.json()[0]["id"] == delivery_id


def test_assign_inactive_driver_returns_409(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    created = client.post("/deliveries", json={"order_id": 101}, headers=driver_headers)
    delivery_id = created.json()["id"]

    response = client.patch(
        f"/deliveries/{delivery_id}/assign/2",
        headers=driver_headers,
    )
    assert response.status_code == 409


def test_full_delivery_progression_syncs_order_status(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    created = client.post(
        "/deliveries",
        json={"order_id": 101, "driver_id": 1},
        headers=driver_headers,
    )
    delivery_id = created.json()["id"]

    picked_up = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "picked_up", "notes": "Picked up from counter"},
        headers=driver_headers,
    )
    assert picked_up.status_code == 200
    assert picked_up.json()["status"] == "picked_up"
    assert picked_up.json()["notes"] == "Picked up from counter"
    assert cart_repository.get_order(101)["status"] == "out_for_delivery"

    in_transit = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "in_transit"},
        headers=driver_headers,
    )
    assert in_transit.status_code == 200
    assert in_transit.json()["status"] == "in_transit"
    assert cart_repository.get_order(101)["status"] == "out_for_delivery"

    delivered = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "delivered"},
        headers=driver_headers,
    )
    assert delivered.status_code == 200
    assert delivered.json()["status"] == "delivered"
    assert cart_repository.get_order(101)["status"] == "delivered"

    after_complete = client.patch(
    f"/deliveries/{delivery_id}/status",
    json={"status": "cancelled"},
    headers=driver_headers,
    )
    assert after_complete.status_code == 409


def test_driver_cannot_update_another_drivers_delivery(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    created = client.post(
        "/deliveries",
        json={"order_id": 101, "driver_id": 1},
        headers=driver_headers,
    )
    second_driver_login = client.post(
        "/drivers/login",
        json={
            "email": "charlie@example.com",
            "password": "SecondDriverPass123!",
        },
    )
    second_driver_headers = {
        "Authorization": f"Bearer {second_driver_login.json()['access_token']}"
    }

    response = client.patch(
        f"/deliveries/{created.json()['id']}/status",
        json={"status": "picked_up"},
        headers=second_driver_headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Delivery is not assigned to this driver"
    assert delivery_repository.get_delivery(created.json()["id"])["status"] == "assigned"


def test_cannot_pick_up_order_that_is_not_ready(
    client: TestClient, driver_headers: dict[str, str]
    ) -> None:

    created = client.post(
    "/deliveries",
    json={"order_id": 102, "driver_id": 1},
    headers=driver_headers,
    )
    delivery_id = created.json()["id"]
    response = client.patch(
    f"/deliveries/{delivery_id}/status",
    json={"status": "picked_up"},
    headers=driver_headers,
    )
    assert response.status_code == 409
    assert cart_repository.get_order(102)["status"] == "placed"


def test_cancelling_delivery_cancels_placed_order(
    client: TestClient, driver_headers: dict[str, str]
    ) -> None:
    created = client.post(
    "/deliveries",
    json={"order_id": 102},
    headers=driver_headers,
    )
    delivery_id = created.json()["id"]
    cancelled = client.patch(
    f"/deliveries/{delivery_id}/status",
    json={"status": "cancelled", "notes": "Customer requested cancellation"},
    headers=driver_headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cart_repository.get_order(102)["status"] == "cancelled"


def test_cannot_advance_unassigned_delivery(
    client: TestClient, driver_headers: dict[str, str]
    ) -> None:
    created = client.post("/deliveries", json={"order_id": 101}, headers=driver_headers)
    delivery_id = created.json()["id"]
    response = client.patch(
    f"/deliveries/{delivery_id}/status",
    json={"status": "picked_up"},
    headers=driver_headers,
    )
    assert response.status_code == 409