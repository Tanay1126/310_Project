from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.repositories import staff_repository


@pytest.fixture
def staff_headers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, dict[str, str]]:
    monkeypatch.setattr(staff_repository, "staff_file", tmp_path / "staff.json")
    staff_repository.staff_file.write_text("[]\n", encoding="utf-8")
    monkeypatch.setenv("ORDER_ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ORDER_ADMIN_PASSWORD", "AdminPassword123")

    client = TestClient(app)
    admin_login = client.post(
        "/admin/login",
        json={
            "email": "admin@example.com",
            "password": "AdminPassword123",
        },
    )
    assert admin_login.status_code == 200
    admin_headers = {
        "Authorization": f"Bearer {admin_login.json()['access_token']}"
    }

    manager = client.post(
        "/admin/staff",
        headers=admin_headers,
        json={
            "name": "Test Manager",
            "email": "manager@example.com",
            "password": "ManagerPassword123",
        },
    )
    assert manager.status_code == 201
    manager_login = client.post(
        "/manager/login",
        json={
            "email": "manager@example.com",
            "password": "ManagerPassword123",
        },
    )
    assert manager_login.status_code == 200
    manager_headers = {
        "Authorization": f"Bearer {manager_login.json()['access_token']}"
    }

    return {"admin": admin_headers, "manager": manager_headers}
