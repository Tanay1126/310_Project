from pathlib import Path
from typing import Any

from app.repositories.json_store import read_records, write_records

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

# JSON file locations and access in the repository, not in route handlers.
restaurant_file = DATA_DIR / "restaurants.json"

def read_restaurants(data_file: Path | None = None) -> list[dict[str, Any]]:
    return read_records(data_file if data_file is not None else restaurant_file)


def get_restaurant_by_id(
    restaurant_id: int, data_file: Path | None = None
) -> dict[str, Any] | None:
    return next(
        (
            record
            for record in read_restaurants(data_file)
            if record["id"] == restaurant_id
        ),
        None,
    )


def create_restaurant(
    record: dict[str, Any], data_file: Path | None = None
) -> dict[str, Any]:
    data_file = data_file if data_file is not None else restaurant_file
    restaurants = read_restaurants(data_file)
    record_with_id = {"id": max((item["id"] for item in restaurants), default=0) + 1, **record}
    restaurants.append(record_with_id)
    write_records(data_file, restaurants)
    return record_with_id


def update_restaurant(
    restaurant_id: int, changes: dict[str, Any], data_file: Path | None = None
) -> dict[str, Any] | None:
    data_file = data_file if data_file is not None else restaurant_file
    restaurants = read_restaurants(data_file)
    restaurant = next((record for record in restaurants if record["id"] == restaurant_id), None)
    if restaurant is None:
        return None
    restaurant.update(changes)
    write_records(data_file, restaurants)
    return restaurant