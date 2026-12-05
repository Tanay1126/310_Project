import json
from pathlib import Path
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import repositories
from app.main import app
from app.repositories import delivery_repository, driver_repository


client = TestClient(app)


def place_order(headers: dict[str, str]) -> dict:
    add_item = client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 1111, "quantity": 1},
    )
    assert add_item.status_code == 200
    response = client.post("/customers/me/checkout", headers=headers)
    assert response.status_code == 201
    return response.json()


def sign_in_manager(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    admin_headers = sign_in_admin(monkeypatch)
    created = client.post(
        "/admin/staff",
        headers=admin_headers,
        json={
            "name": "Alex Manager",
            "email": "manager@example.com",
            "password": "ManagerPassword123",
        },
    )
    assert created.status_code == 201
    response = client.post(
        "/manager/login",
        json={
            "email": "manager@example.com",
            "password": "ManagerPassword123",
        },
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def sign_in_admin(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    monkeypatch.setenv("ORDER_ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ORDER_ADMIN_PASSWORD", "AdminPassword123")
    response = client.post(
        "/admin/login",
        json={
            "email": "admin@example.com",
            "password": "AdminPassword123",
        },
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def isolated_workflow_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Copy repository data into temporary files so tests do not alter source fixtures.
    source_data = Path(__file__).resolve().parents[1] / "data"
    for repository, field, filename in (
        (repositories.restaurant_repository, "restaurant_file", "restaurants.json"),
        (repositories.menu_repository, "menu_file", "menus.json"),
        (repositories.menu_repository, "category_file", "categories.json"),
        (repositories.menu_repository, "item_file", "items.json"),
        (repositories.customer_repository, "customer_file", "customers.json"),
        (repositories.cart_repository, "cart_file", "carts.json"),
        (repositories.cart_repository, "order_file", "orders.json"),
        (repositories.staff_repository, "staff_file", "staff.json"),
    ):
        isolated_file = tmp_path / filename
        isolated_file.write_bytes((source_data / filename).read_bytes())
        monkeypatch.setattr(repository, field, isolated_file)

    drivers_file = tmp_path / "drivers.json"
    drivers_file.write_text(
        json.dumps(
            [
                {
                    "id": 1,
                    "name": "Test Driver",
                    "email": "driver@example.com",
                    "role": "driver",
                    "active": True,
                }
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    deliveries_file = tmp_path / "deliveries.json"
    deliveries_file.write_text("[]\n", encoding="utf-8")
    monkeypatch.setattr(driver_repository, "driver_file", drivers_file)
    monkeypatch.setattr(delivery_repository, "delivery_file", deliveries_file)


def register_customer(email: str = "customer@example.com") -> dict:
    # Create a customer through the public API for workflow test setup.
    response = client.post(
        "/customers/",
        json={
            "name": "Alex Customer",
            "email": email,
            "password": "CorrectHorse123",
            "delivery_address": "10 Main Street",
        },
    )
    assert response.status_code == 201
    return response.json()


def sign_in(email: str = "customer@example.com") -> str:
    # Sign in through the API and return the bearer token for authenticated requests.
    response = client.post(
        "/customers/login",
        json={"email": email, "password": "CorrectHorse123"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_registration_authentication_and_customer_ownership(
    isolated_workflow_data: None,
) -> None:
    # Verify registration, authentication, ownership, updates, and deactivation.
    response = client.get("/customers/me/cart")
    assert response.status_code == 401

    customer = register_customer()
    # Password data must be stored securely and excluded from the response.
    assert customer["role"] == "customer"
    assert "password_hash" not in customer
    persisted_customer = repositories.customer_repository.get_customer(customer["id"])
    assert persisted_customer is not None
    assert persisted_customer["password_hash"] != "CorrectHorse123"
    assert "password" not in persisted_customer
    token = sign_in("CUSTOMER@example.com")
    # Email matching should be case-insensitive and produce an authenticated cart.
    headers = {"Authorization": f"Bearer {token}"}

    cart = client.get("/customers/me/cart", headers=headers)
    assert cart.status_code == 200
    assert cart.json()["customer_id"] == customer["id"]

    duplicate = client.post(
        "/customers/",
        json={
            "name": "Duplicate",
            "email": "CUSTOMER@example.com",
            "password": "CorrectHorse123",
            "delivery_address": "Another address",
        },
    )
    # Duplicate normalized emails should be rejected.
    assert duplicate.status_code == 409

    updated = client.patch(
        "/customers/me",
        headers=headers,
        json={"delivery_address": "20 Main Street"},
    )
    assert updated.status_code == 200
    assert updated.json()["delivery_address"] == "20 Main Street"
    # Deactivation should immediately invalidate existing bearer access.
    deactivated = client.delete("/customers/me", headers=headers)
    assert deactivated.status_code == 204
    assert client.get("/customers/me/cart", headers=headers).status_code == 401


def test_authentication_and_cart_client_errors_are_documented_by_status(
    isolated_workflow_data: None,
) -> None:
    register_customer()

    wrong_password = client.post(
        "/customers/login",
        json={"email": "customer@example.com", "password": "WrongPassword123"},
    )
    assert wrong_password.status_code == 401

    invalid_token = client.get(
        "/customers/me/cart",
        headers={"Authorization": "Bearer invalid.token"},
    )
    assert invalid_token.status_code == 401

    headers = {"Authorization": f"Bearer {sign_in()}"}
    missing_item = client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 999999, "quantity": 1},
    )
    assert missing_item.status_code == 404

    invalid_quantity = client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 1111, "quantity": 100},
    )
    assert invalid_quantity.status_code == 422


def test_integration_customer_menu_cart_checkout_preserves_order_snapshot(
    isolated_workflow_data: None,
) -> None:
    # Confirm checkout uses current prices and stores customer and order details.
    register_customer()
    headers = {"Authorization": f"Bearer {sign_in()}"}

    add_item = client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 1111, "quantity": 2},
    )
    assert add_item.status_code == 200
    assert add_item.json()["total"] == 10.8

    second_restaurant_item = client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 2111, "quantity": 1},
    )
    assert second_restaurant_item.status_code == 409

    # Simulate a menu price change after the customer adds the item.
    items = json.loads(repositories.menu_repository.item_file.read_text())
    items[0]["price"] = 6.25
    repositories.menu_repository.item_file.write_text(json.dumps(items))

    order_response = client.post("/customers/me/checkout", headers=headers)
    # Checkout should use the new price and preserve it in the order.
    assert order_response.status_code == 201
    order = order_response.json()
    assert order["total"] == 12.5
    assert order["items"][0]["unit_price"] == 6.25
    assert order["restaurant_id"] == 1
    assert order["customer_name"] == "Alex Customer"
    assert order["restaurant_name"] == "Sushi Place"
    assert order["delivery_address"] == "10 Main Street"
    assert datetime.fromisoformat(order["created_at"]).tzinfo is not None

    cart = client.get("/customers/me/cart", headers=headers).json()
    # Successful checkout should clear the cart and persist one order.
    assert cart["items"] == []
    assert cart["total"] == 0
    assert client.get(f"/customers/me/orders/{order['id']}", headers=headers).json() == order
    persisted_orders = json.loads(repositories.cart_repository.order_file.read_text())
    assert persisted_orders[0]["id"] == order["id"]
    assert persisted_orders[0]["restaurant_name"] == "Sushi Place"
    assert persisted_orders[0]["created_at"] == order["created_at"]
    persisted_deliveries = json.loads(
        delivery_repository.delivery_file.read_text()
    )
    assert len(persisted_deliveries) == 1
    assert persisted_deliveries[0]["order_id"] == order["id"]
    assert persisted_deliveries[0]["driver_id"] == 1
    assert persisted_deliveries[0]["status"] == "assigned"


def test_checkout_requires_active_driver_and_keeps_cart(
    isolated_workflow_data: None,
) -> None:
    register_customer()
    headers = {"Authorization": f"Bearer {sign_in()}"}
    client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 1111, "quantity": 1},
    )
    driver_repository.driver_file.write_text("[]\n", encoding="utf-8")

    response = client.post("/customers/me/checkout", headers=headers)

    assert response.status_code == 409
    assert response.json()["detail"] == "No active drivers are available for this order"
    assert json.loads(repositories.cart_repository.order_file.read_text()) == []
    assert json.loads(delivery_repository.delivery_file.read_text()) == []
    assert client.get("/customers/me/cart", headers=headers).json()["items"]


def test_checkout_balances_assignments_between_active_drivers(
    isolated_workflow_data: None,
) -> None:
    driver_repository.driver_file.write_text(
        json.dumps(
            [
                {
                    "id": 1,
                    "name": "First",
                    "email": "first@example.com",
                    "role": "driver",
                    "active": True,
                },
                {
                    "id": 2,
                    "name": "Second",
                    "email": "second@example.com",
                    "role": "driver",
                    "active": True,
                },
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    register_customer()
    headers = {"Authorization": f"Bearer {sign_in()}"}

    first_order = place_order(headers)
    second_order = place_order(headers)

    deliveries = json.loads(delivery_repository.delivery_file.read_text())
    assert [(delivery["order_id"], delivery["driver_id"]) for delivery in deliveries] == [
        (first_order["id"], 1),
        (second_order["id"], 2),
    ]


def test_regression_unavailable_menu_item_prevents_checkout_and_keeps_cart(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # An unavailable item should block checkout without clearing the cart.
    register_customer()
    headers = {"Authorization": f"Bearer {sign_in()}"}
    client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 1111, "quantity": 1},
    )

    manager_headers = sign_in_manager(monkeypatch)
    update_response = client.patch(
        "/restaurants/1/menu-items/1111",
        headers=manager_headers,
        json={"available": False},
    )
    assert update_response.status_code == 200
    assert update_response.json()["available"] is False
    # Adding the now-unavailable item should fail while preserving the original cart.
    add_unavailable = client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 1111, "quantity": 1},
    )
    assert add_unavailable.status_code == 409

    response = client.post("/customers/me/checkout", headers=headers)
    assert response.status_code == 409
    assert client.get("/customers/me/cart", headers=headers).json()["items"][0]["item_id"] == 1111
    assert json.loads(repositories.cart_repository.order_file.read_text()) == []


def test_checkout_order_persistence_failure_keeps_cart_and_creates_no_order(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    register_customer()
    headers = {"Authorization": f"Bearer {sign_in()}"}
    added = client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 1111, "quantity": 2},
    )
    assert added.status_code == 200
    original_cart = added.json()

    def fail_create_order(order: dict) -> dict:
        raise OSError("simulated order persistence failure")

    monkeypatch.setattr(
        repositories.cart_repository, "create_order", fail_create_order
    )
    failure_client = TestClient(app, raise_server_exceptions=False)
    response = failure_client.post("/customers/me/checkout", headers=headers)

    assert response.status_code == 500
    assert client.get("/customers/me/cart", headers=headers).json() == original_cart
    assert json.loads(repositories.cart_repository.order_file.read_text()) == []
    assert json.loads(delivery_repository.delivery_file.read_text()) == []


def test_cart_quantity_remove_clear_and_empty_checkout(
    isolated_workflow_data: None,
) -> None:
    # Cover cart quantity changes, removal, clearing, and empty checkout rejection.
    register_customer()
    headers = {"Authorization": f"Bearer {sign_in()}"}
    client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 1111, "quantity": 1},
    )

    updated = client.patch(
        "/customers/me/cart/items/1111",
        headers=headers,
        json={"quantity": 3},
    )
    assert updated.status_code == 200
    assert updated.json()["total"] == 16.2

    # Removing the only item should leave an empty cart.
    removed = client.delete("/customers/me/cart/items/1111", headers=headers)
    assert removed.status_code == 200
    assert removed.json()["items"] == []

    client.post(
        "/customers/me/cart/items",
        headers=headers,
        json={"item_id": 1211, "quantity": 1},
    )
    cleared = client.delete("/customers/me/cart", headers=headers)
    # Clearing a cart should also remove its restaurant restriction.
    assert cleared.status_code == 200
    assert cleared.json()["items"] == []
    assert cleared.json()["restaurant_id"] is None

    empty_checkout = client.post("/customers/me/checkout", headers=headers)
    assert empty_checkout.status_code == 409


def test_orders_are_not_visible_to_other_customers_and_openapi_documents_workflow(
    isolated_workflow_data: None,
) -> None:
    # Verify cross-customer isolation and OpenAPI exposure of the checkout workflow.
    register_customer()
    owner_headers = {"Authorization": f"Bearer {sign_in()}"}
    client.post(
        "/customers/me/cart/items",
        headers=owner_headers,
        json={"item_id": 1111, "quantity": 1},
    )
    order = client.post("/customers/me/checkout", headers=owner_headers).json()

    register_customer("other@example.com")
    other_headers = {"Authorization": f"Bearer {sign_in('other@example.com')}"}
    response = client.get(
        f"/customers/me/orders/{order['id']}",
        headers=other_headers,
    )
    # Another customer must receive not-found rather than access to the order.
    assert response.status_code == 404

    schema = client.get("/openapi.json").json()
    assert schema["info"]["version"] == "1.0.0"
    assert schema["components"]["securitySchemes"]["BearerAuth"]["type"] == "http"
    assert schema["components"]["securitySchemes"]["BearerAuth"]["scheme"] == "bearer"
    assert "BearerAuth" in str(schema["paths"]["/customers/me/cart"]["get"]["security"])
    assert "/customers/me/checkout" in schema["paths"]
    assert "Revalidates the customer" in schema["paths"]["/customers/me/checkout"]["post"]["description"]


def test_customer_order_history_and_delivery_progress_are_scoped_to_owner(
    isolated_workflow_data: None,
) -> None:
    register_customer()
    owner_headers = {"Authorization": f"Bearer {sign_in()}"}
    order = place_order(owner_headers)

    history = client.get("/customers/me/orders", headers=owner_headers)
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["id"] == order["id"]
    assert history.json()[0]["items"][0]["name"] == order["items"][0]["name"]
    assert history.json()[0]["total"] == order["total"]

    progress = client.get(
        f"/customers/me/orders/{order['id']}/delivery",
        headers=owner_headers,
    )
    assert progress.status_code == 200
    assert progress.json()["order_id"] == order["id"]
    assert progress.json()["status"] == "assigned"
    assert progress.json()["updated_at"]

    assert client.get(
        f"/customers/me/orders/{order['id']}/delivery"
    ).status_code == 401

    register_customer("other@example.com")
    other_headers = {"Authorization": f"Bearer {sign_in('other@example.com')}"}
    assert client.get(
        f"/customers/me/orders/{order['id']}/delivery",
        headers=other_headers,
    ).status_code == 404


def test_manager_can_progress_order_through_valid_lifecycle(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    register_customer()
    customer_headers = {"Authorization": f"Bearer {sign_in()}"}
    order = place_order(customer_headers)
    manager_headers = sign_in_manager(monkeypatch)

    manager_orders = client.get("/orders", headers=manager_headers)
    assert manager_orders.status_code == 200
    assert [entry["id"] for entry in manager_orders.json()] == [order["id"]]
    manager_order = client.get(
        f"/orders/{order['id']}",
        headers=manager_headers,
    )
    assert manager_order.status_code == 200
    assert manager_order.json()["status"] == "placed"

    for next_status in (
        "confirmed",
        "preparing",
        "ready",
        "out_for_delivery",
        "delivered",
    ):
        response = client.patch(
            f"/orders/{order['id']}/status",
            headers=manager_headers,
            json={"status": next_status},
        )
        assert response.status_code == 200
        assert response.json()["status"] == next_status

    persisted_orders = json.loads(repositories.cart_repository.order_file.read_text())
    assert persisted_orders[0]["status"] == "delivered"


def test_order_status_updates_reject_unauthorized_and_invalid_transitions(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    register_customer()
    customer_headers = {"Authorization": f"Bearer {sign_in()}"}
    order = place_order(customer_headers)

    unauthenticated_update = client.patch(
        f"/orders/{order['id']}/status",
        json={"status": "confirmed"},
    )
    assert unauthenticated_update.status_code == 401
    customer_list = client.get("/orders", headers=customer_headers)
    assert customer_list.status_code == 403

    customer_update = client.patch(
        f"/orders/{order['id']}/status",
        headers=customer_headers,
        json={"status": "confirmed"},
    )
    assert customer_update.status_code == 403

    manager_headers = sign_in_manager(monkeypatch)
    skipped_status = client.patch(
        f"/orders/{order['id']}/status",
        headers=manager_headers,
        json={"status": "preparing"},
    )
    assert skipped_status.status_code == 409

    unknown_status = client.patch(
        f"/orders/{order['id']}/status",
        headers=manager_headers,
        json={"status": "shipped"},
    )
    assert unknown_status.status_code == 422
    assert client.get(
        f"/customers/me/orders/{order['id']}",
        headers=customer_headers,
    ).json()["status"] == "placed"


def test_admin_login_requires_configured_credentials(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ORDER_ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("ORDER_ADMIN_PASSWORD", raising=False)

    response = client.post(
        "/admin/login",
        json={
            "email": "admin@example.com",
            "password": "AdminPassword123",
        },
    )
    assert response.status_code == 503


def test_admin_provisions_and_revokes_manager_accounts(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repositories.staff_repository.staff_file.write_text("[]\n", encoding="utf-8")
    admin_headers = sign_in_admin(monkeypatch)
    created = client.post(
        "/admin/staff",
        headers=admin_headers,
        json={
            "name": "Alex Manager",
            "email": "manager@example.com",
            "password": "ManagerPassword123",
        },
    )

    assert created.status_code == 201
    manager = created.json()
    assert manager == {
        "id": 1,
        "name": "Alex Manager",
        "email": "manager@example.com",
        "role": "restaurant_manager",
        "active": True,
    }

    duplicate = client.post(
        "/admin/staff",
        headers=admin_headers,
        json={
            "name": "Duplicate Manager",
            "email": "MANAGER@example.com",
            "password": "ManagerPassword123",
        },
    )
    assert duplicate.status_code == 409

    manager_login = client.post(
        "/manager/login",
        json={
            "email": "MANAGER@example.com",
            "password": "ManagerPassword123",
        },
    )
    assert manager_login.status_code == 200
    manager_headers = {
        "Authorization": f"Bearer {manager_login.json()['access_token']}"
    }

    assert client.get("/admin/staff").status_code == 401
    assert client.get("/admin/staff", headers=manager_headers).status_code == 403
    assert client.get("/admin/staff", headers=admin_headers).json() == [manager]
    manager_attempt = client.post(
        "/admin/staff",
        headers=manager_headers,
        json={
            "name": "Unauthorized Manager",
            "email": "unauthorized@example.com",
            "password": "ManagerPassword123",
        },
    )
    assert manager_attempt.status_code == 403

    revoked = client.delete(
        f"/admin/staff/{manager['id']}",
        headers=admin_headers,
    )
    assert revoked.status_code == 204
    assert client.get("/orders", headers=manager_headers).status_code == 403
    assert client.post(
        "/manager/login",
        json={
            "email": "manager@example.com",
            "password": "ManagerPassword123",
        },
    ).status_code == 401

    persisted_staff = json.loads(
        repositories.staff_repository.staff_file.read_text()
    )
    assert persisted_staff[0]["active"] is False
    assert persisted_staff[0]["password_hash"] != "ManagerPassword123"
    assert "password" not in persisted_staff[0]


def test_staff_roles_protect_restaurant_writes_and_admin_can_use_manager_features(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    register_customer()
    customer_headers = {"Authorization": f"Bearer {sign_in()}"}
    admin_headers = sign_in_admin(monkeypatch)

    unauthenticated = client.patch(
        "/restaurants/1",
        json={"description": "Unauthorized edit"},
    )
    assert unauthenticated.status_code == 401
    customer_write = client.patch(
        "/restaurants/1",
        headers=customer_headers,
        json={"description": "Unauthorized edit"},
    )
    assert customer_write.status_code == 403

    created_manager = client.post(
        "/admin/staff",
        headers=admin_headers,
        json={
            "name": "Alex Manager",
            "email": "manager@example.com",
            "password": "ManagerPassword123",
        },
    )
    assert created_manager.status_code == 201
    manager_login = client.post(
        "/manager/login",
        json={
            "email": "manager@example.com",
            "password": "ManagerPassword123",
        },
    )
    manager_headers = {
        "Authorization": f"Bearer {manager_login.json()['access_token']}"
    }

    manager_update = client.patch(
        "/restaurants/1",
        headers=manager_headers,
        json={"description": "Manager update"},
    )
    assert manager_update.status_code == 200
    assert client.get("/orders", headers=admin_headers).status_code == 200
    assert client.get(
        "/reports/summary", headers=admin_headers
    ).status_code == 200


def test_customer_can_cancel_only_their_eligible_orders(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    register_customer()
    owner_headers = {"Authorization": f"Bearer {sign_in()}"}
    order = place_order(owner_headers)

    register_customer("other@example.com")
    other_headers = {"Authorization": f"Bearer {sign_in('other@example.com')}"}
    other_cancel = client.post(
        f"/customers/me/orders/{order['id']}/cancel",
        headers=other_headers,
    )
    assert other_cancel.status_code == 404

    placed_cancel = client.post(
        f"/customers/me/orders/{order['id']}/cancel",
        headers=owner_headers,
    )
    assert placed_cancel.status_code == 200
    assert placed_cancel.json()["status"] == "cancelled"

    second_order = place_order(owner_headers)
    manager_headers = sign_in_manager(monkeypatch)
    confirmed = client.patch(
        f"/orders/{second_order['id']}/status",
        headers=manager_headers,
        json={"status": "confirmed"},
    )
    assert confirmed.status_code == 200
    confirmed_cancel = client.post(
        f"/customers/me/orders/{second_order['id']}/cancel",
        headers=owner_headers,
    )
    assert confirmed_cancel.status_code == 200
    assert confirmed_cancel.json()["status"] == "cancelled"

    third_order = place_order(owner_headers)
    client.patch(
        f"/orders/{third_order['id']}/status",
        headers=manager_headers,
        json={"status": "confirmed"},
    )
    client.patch(
        f"/orders/{third_order['id']}/status",
        headers=manager_headers,
        json={"status": "preparing"},
    )
    ineligible_cancel = client.post(
        f"/customers/me/orders/{third_order['id']}/cancel",
        headers=owner_headers,
    )
    assert ineligible_cancel.status_code == 409


def test_manager_report_uses_delivered_revenue_and_non_cancelled_item_counts(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    register_customer()
    customer_headers = {"Authorization": f"Bearer {sign_in()}"}
    manager_headers = sign_in_manager(monkeypatch)

    delivered_order = place_order(customer_headers)
    for next_status in (
        "confirmed",
        "preparing",
        "ready",
        "out_for_delivery",
        "delivered",
    ):
        response = client.patch(
            f"/orders/{delivered_order['id']}/status",
            headers=manager_headers,
            json={"status": next_status},
        )
        assert response.status_code == 200

    pending_order = place_order(customer_headers)
    cancelled_order = place_order(customer_headers)
    cancelled = client.post(
        f"/customers/me/orders/{cancelled_order['id']}/cancel",
        headers=customer_headers,
    )
    assert cancelled.status_code == 200

    response = client.get("/reports/summary", headers=manager_headers)

    assert response.status_code == 200
    report = response.json()
    assert report["revenue_by_restaurant"] == [
        {
            "restaurant_id": delivered_order["restaurant_id"],
            "restaurant_name": "Sushi Place",
            "revenue": delivered_order["total"],
        }
    ]
    assert report["most_ordered_items"] == [
        {"item_id": 1111, "name": "Mochi", "quantity_ordered": 2}
    ]
    assert report["order_counts_by_status"] == {
        "placed": 1,
        "confirmed": 0,
        "preparing": 0,
        "ready": 0,
        "out_for_delivery": 0,
        "delivered": 1,
        "cancelled": 1,
    }
    assert pending_order["status"] == "placed"


def test_manager_report_requires_auth_and_returns_zeroes_without_orders(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert client.get("/reports/summary").status_code == 401
    register_customer()
    customer_headers = {"Authorization": f"Bearer {sign_in()}"}
    assert client.get(
        "/reports/summary", headers=customer_headers
    ).status_code == 403

    manager_headers = sign_in_manager(monkeypatch)
    response = client.get("/reports/summary", headers=manager_headers)

    assert response.status_code == 200
    assert response.json() == {
        "revenue_by_restaurant": [],
        "most_ordered_items": [],
        "order_counts_by_status": {
            "placed": 0,
            "confirmed": 0,
            "preparing": 0,
            "ready": 0,
            "out_for_delivery": 0,
            "delivered": 0,
            "cancelled": 0,
        },
    }


def test_existing_order_remains_unchanged_after_customer_restaurant_and_menu_updates(
    isolated_workflow_data: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Later changes to customer details, restaurant metadata, or menu items must not alter placed orders.
    register_customer()
    customer_headers = {"Authorization": f"Bearer {sign_in()}"}
    original_order = place_order(customer_headers)
    assert original_order["customer_name"] == "Alex Customer"
    assert original_order["restaurant_name"] == "Sushi Place"
    assert original_order["delivery_address"] == "10 Main Street"
    assert original_order["items"] == [
        {
            "item_id": 1111,
            "name": "Mochi",
            "unit_price": 5.4,
            "quantity": 1,
            "line_total": 5.4,
        }
    ]

    # Update customer name and delivery address.
    customer_update = client.patch(
        "/customers/me",
        headers=customer_headers,
        json={
            "name": "Jordan Updated",
            "delivery_address": "999 New Boulevard",
        },
    )
    assert customer_update.status_code == 200

    # Update restaurant name and menu item name/price, then remove the item from the catalog.
    manager_headers = sign_in_manager(monkeypatch)
    restaurant_update = client.patch(
        "/restaurants/1",
        headers=manager_headers,
        json={"name": "Renamed Sushi Bistro"},
    )
    assert restaurant_update.status_code == 200

    item_update = client.patch(
        "/restaurants/1/menu-items/1111",
        headers=manager_headers,
        json={"name": "Deluxe Mochi", "price": 19.99, "available": False},
    )
    assert item_update.status_code == 200

    remaining_items = [
        item
        for item in json.loads(repositories.menu_repository.item_file.read_text())
        if item["id"] != 1111
    ]
    repositories.menu_repository.item_file.write_text(json.dumps(remaining_items))

    # Both customer and manager order endpoints must still return the exact original snapshot.
    customer_fetched = client.get(
        f"/customers/me/orders/{original_order['id']}",
        headers=customer_headers,
    )
    assert customer_fetched.status_code == 200
    assert customer_fetched.json() == original_order

    manager_fetched = client.get(
        f"/orders/{original_order['id']}",
        headers=manager_headers,
    )
    assert manager_fetched.status_code == 200
    assert manager_fetched.json() == original_order

    persisted_orders = json.loads(repositories.cart_repository.order_file.read_text())
    assert persisted_orders == [original_order]