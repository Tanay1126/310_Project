import json
from pathlib import Path
from typing import Any


DATA_DIR = Path(__file__).resolve().parents[2] / "data"
delivery_file = DATA_DIR / "deliveries.json"


def _read_deliveries() -> list[dict[str, Any]]:
    with delivery_file.open(encoding="utf-8") as file:
        return json.load(file)


def _write_deliveries(deliveries: list[dict[str, Any]]) -> None:
    with delivery_file.open("w", encoding="utf-8") as file:
        json.dump(deliveries, file, ensure_ascii=False, indent=2)
        file.write("\n")


def list_deliveries() -> list[dict[str, Any]]:
    return _read_deliveries()


def get_delivery(delivery_id: int) -> dict[str, Any] | None:
    return next(
        (record for record in _read_deliveries() if record["id"] == delivery_id),
        None,
    )


def get_delivery_by_order_id(order_id: int) -> dict[str, Any] | None:
    return next(
        (record for record in _read_deliveries() if record["order_id"] == order_id),
        None,
    )


def list_delivery_by_driver_id(driver_id: int) -> list[dict[str, Any]]:
    return [record for record in _read_deliveries() if record["driver_id"] == driver_id]


def create_delivery(record: dict[str, Any]) -> dict[str, Any]:
    deliveries = _read_deliveries()
    created = {
        "id": max((item["id"] for item in deliveries), default=0) + 1,
        **record,
    }
    deliveries.append(created)
    _write_deliveries(deliveries)
    return created


def update_delivery(delivery_id: int, updates: dict[str, Any]) -> dict[str, Any] | None:
    deliveries = _read_deliveries()
    record = next((item for item in deliveries if item["id"] == delivery_id), None)
    if record is None:
        return None
    record.update(updates)
    _write_deliveries(deliveries)
    return record
