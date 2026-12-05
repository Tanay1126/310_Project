from pathlib import Path
from typing import Any

from app.repositories.json_store import read_records, write_records

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

menu_file = DATA_DIR / "menus.json"
category_file = DATA_DIR / "categories.json"
item_file = DATA_DIR / "items.json"

def read_menus(data_file: Path | None = None) -> list[dict[str, Any]]:
    return read_records(data_file if data_file is not None else menu_file)


def read_categories(data_file: Path | None = None) -> list[dict[str, Any]]:
    return read_records(data_file if data_file is not None else category_file)


def read_items(data_file: Path | None = None) -> list[dict[str, Any]]:
    return read_records(data_file if data_file is not None else item_file)


def create_item(record: dict[str, Any], data_file: Path | None = None) -> dict[str, Any]:
    data_file = data_file if data_file is not None else item_file
    items = read_items(data_file)
    item_with_id = {"id": max((item["id"] for item in items), default=0) + 1, **record}
    items.append(item_with_id)
    write_records(data_file, items)
    return item_with_id


def update_item(
    item_id: int, changes: dict[str, Any], data_file: Path | None = None
) -> dict[str, Any] | None:
    data_file = data_file if data_file is not None else item_file
    items = read_items(data_file)
    item = next((record for record in items if record["id"] == item_id), None)
    if item is None:
        return None
    item.update(changes)
    write_records(data_file, items)
    return item