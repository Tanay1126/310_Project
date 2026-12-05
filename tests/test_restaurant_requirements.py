import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import repositories
from app.main import app
from app.repositories.restaurant_repository import get_restaurant_by_id

client = TestClient(app)


@pytest.fixture
def isolated_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, bytes]:
    source_data = Path(__file__).resolve().parents[1] / "data"
    source_restaurant_path = source_data / "restaurants.json"
    original_restaurant_data = source_restaurant_path.read_bytes()
    restaurant_path = tmp_path / "restaurants.json"
    item_path = tmp_path / "items.json"
    restaurant_path.write_bytes(original_restaurant_data)
    item_path.write_bytes((source_data / "items.json").read_bytes())
    monkeypatch.setattr(repositories.restaurant_repository, "restaurant_file", restaurant_path)
    monkeypatch.setattr(repositories.menu_repository, "item_file", item_path)
    return source_restaurant_path, original_restaurant_data


def test_restaurant_search_and_filters(isolated_data: tuple[Path, bytes]) -> None:
    response = client.get("/restaurants/", params={"q": "sushi", "cuisine": "japan"})
    assert response.status_code == 200
    assert [restaurant["id"] for restaurant in response.json()] == [1]

    response = client.get("/restaurants/", params={"min_rating": 4.5})
    assert response.status_code == 200
    assert [restaurant["id"] for restaurant in response.json()] == [1, 2]


def test_repository_get_restaurant_by_id(tmp_path: Path) -> None:
    restaurant_path = tmp_path / "restaurants.json"
    restaurant_path.write_text(
        '[{"id": 1, "name": "First"}, {"id": 2, "name": "Second"}]',
        encoding="utf-8",
    )

    assert get_restaurant_by_id(2, data_file=restaurant_path) == {
        "id": 2,
        "name": "Second",
    }
    assert get_restaurant_by_id(3, data_file=restaurant_path) is None


def test_read_menu_and_its_items(isolated_data: tuple[Path, bytes]) -> None:
    response = client.get("/restaurants/1/menus/11")
    assert response.status_code == 200
    assert response.json()["categories"][0]["items"][0]["name"] == "Mochi"

    response = client.get("/restaurants/1/menus/11/items")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [1111]


def test_read_menu_items_distinguishes_empty_and_missing_menu(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item_path = tmp_path / "items.json"
    item_path.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(repositories.menu_repository, "item_file", item_path)

    response = client.get("/restaurants/1/menus/11/items")
    assert response.status_code == 200
    assert response.json() == []

    response = client.get("/restaurants/1/menus/999/items")
    assert response.status_code == 404


def test_create_and_update_restaurant(
    isolated_data: tuple[Path, bytes],
    staff_headers: dict[str, dict[str, str]],
) -> None:
    source_restaurant_path, original_restaurant_data = isolated_data
    response = client.post(
        "/restaurants/",
        headers=staff_headers["manager"],
        json={"name": "New Bistro", "cuisine": "French", "rating": 4.8},
    )
    assert response.status_code == 201
    restaurant_id = response.json()["id"]

    response = client.patch(
        f"/restaurants/{restaurant_id}",
        headers=staff_headers["manager"],
        json={"description": "A neighborhood restaurant"},
    )
    assert response.status_code == 200
    assert response.json()["description"] == "A neighborhood restaurant"
    assert response.json()["name"] == "New Bistro"

    records = json.loads(repositories.restaurant_repository.restaurant_file.read_text())
    assert records[-1]["id"] == restaurant_id
    assert source_restaurant_path.read_bytes() == original_restaurant_data


def test_create_read_and_update_menu_item(
    isolated_data: tuple[Path, bytes],
    staff_headers: dict[str, dict[str, str]],
) -> None:
    response = client.post(
        "/restaurants/1/menu-items",
        headers=staff_headers["manager"],
        json={"category_id": 111, "name": "Dorayaki", "price": 4.25},
    )
    assert response.status_code == 201
    item_id = response.json()["id"]

    response = client.get(f"/restaurants/1/menu-items/{item_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Dorayaki"

    response = client.patch(
        f"/restaurants/1/menu-items/{item_id}",
        headers=staff_headers["manager"],
        json={"price": 4.5},
    )
    assert response.status_code == 200
    assert response.json()["price"] == 4.5

    response = client.post(
        "/menus/1/menu-items",
        json={"category_id": 999999, "name": "Orphan", "price": 1.0},
    )
    assert response.status_code == 404
