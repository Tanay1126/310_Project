import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.auth import hash_password
from app.main import app
from app.repositories import driver_repository


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


@pytest.fixture(autouse=True)
def isolated_driver_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect driver_repository to a temporary driver.json for each test."""
    drivers_file = tmp_path / "driver.json"
    _write_json(
        drivers_file,
        [
            {
                "id": 1,
                "name": "Alice Driver",
                "email": "alice@example.com",
                "role": "driver",
                "active": True,
                **hash_password("DriverPass123!"),
            }
        ],
    )
    monkeypatch.setattr(driver_repository, "driver_file", drivers_file)
    return drivers_file


@pytest.fixture()
def client() -> TestClient:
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


def test_driver_login_success(client: TestClient) -> None:
    response = client.post(
        "/drivers/login",
        json={"email": "ALICE@EXAMPLE.COM", "password": "DriverPass123!"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["role"] == "driver"
    assert isinstance(body["access_token"], str) and len(body["access_token"]) > 0


def test_driver_login_invalid_credentials(client: TestClient) -> None:
    wrong_pw = client.post(
        "/drivers/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401

    unknown_email = client.post(
        "/drivers/login",
        json={"email": "nobody@example.com", "password": "DriverPass123!"},
    )
    assert unknown_email.status_code == 401


def test_drivers_endpoints_require_auth(client: TestClient) -> None:
    assert client.get("/drivers").status_code == 401
    assert (
        client.post(
            "/drivers",
            json={
                "name": "New Driver",
                "email": "new@example.com",
                "password": "Password123!",
            },
        ).status_code
        == 401
    )
    assert client.delete("/drivers/1").status_code == 401


def test_create_and_list_drivers(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    created = client.post(
        "/drivers",
        json={
            "name": "  Bob Courier  ",
            "email": "  BOB@Example.com ",
            "password": "StrongPassword123!",
        },
        headers=driver_headers,
    )
    assert created.status_code == 201
    data = created.json()
    assert data == {
        "id": 2,
        "name": "Bob Courier",
        "email": "bob@example.com",
        "role": "driver",
        "active": True,
    }
    assert "password" not in data
    assert "password_hash" not in data

    login = client.post(
        "/drivers/login",
        json={"email": "bob@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200

    listed = client.get("/drivers", headers=driver_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 2


def test_admin_can_create_driver(
    client: TestClient,
    staff_headers: dict[str, dict[str, str]],
) -> None:
    created = client.post(
        "/drivers",
        json={
            "name": "New Driver",
            "email": "new@example.com",
            "password": "StrongPassword123!",
        },
        headers=staff_headers["admin"],
    )

    assert created.status_code == 201
    assert created.json()["email"] == "new@example.com"

    manager_attempt = client.post(
        "/drivers",
        json={
            "name": "Unauthorized Driver",
            "email": "unauthorized@example.com",
            "password": "StrongPassword123!",
        },
        headers=staff_headers["manager"],
    )
    assert manager_attempt.status_code == 403


def test_create_driver_rejects_duplicate_email(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    response = client.post(
        "/drivers",
        json={
            "name": "Duplicate Alice",
            "email": "ALICE@example.com",
            "password": "AnotherPassword123!",
        },
        headers=driver_headers,
    )
    assert response.status_code == 409


def test_create_driver_validation_errors(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    blank_name = client.post(
        "/drivers",
        json={"name": "   ", "email": "valid@example.com", "password": "Password123!"},
        headers=driver_headers,
    )
    assert blank_name.status_code == 422

    short_pw = client.post(
        "/drivers",
        json={"name": "Short PW", "email": "valid@example.com", "password": "123"},
        headers=driver_headers,
    )
    assert short_pw.status_code == 422


def test_deactivate_driver_revokes_access_and_blocks_login(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    client.post(
        "/drivers",
        json={
            "name": "Charlie Driver",
            "email": "charlie@example.com",
            "password": "CharliePass123!",
        },
        headers=driver_headers,
    )
    charlie_login = client.post(
        "/drivers/login",
        json={"email": "charlie@example.com", "password": "CharliePass123!"},
    )
    charlie_headers = {"Authorization": f"Bearer {charlie_login.json()['access_token']}"}

    assert client.get("/drivers", headers=charlie_headers).status_code == 200

    deactivated = client.delete("/drivers/2", headers=driver_headers)
    assert deactivated.status_code == 204

    assert client.get("/drivers", headers=charlie_headers).status_code == 403
    assert (
        client.post(
            "/drivers/login",
            json={"email": "charlie@example.com", "password": "CharliePass123!"},
        ).status_code
        == 401
    )


def test_deactivate_nonexistent_driver_returns_404(
    client: TestClient, driver_headers: dict[str, str]
) -> None:
    response = client.delete("/drivers/999", headers=driver_headers)
    assert response.status_code == 404
