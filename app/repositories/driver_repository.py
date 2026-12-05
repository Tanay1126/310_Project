import json
from pathlib import Path
from typing import Any


DATA_DIR = Path(__file__).resolve().parents[2] / "data"
driver_file = DATA_DIR / "drivers.json"


def _read_drivers() -> list[dict[str, Any]]:
    with driver_file.open(encoding="utf-8") as file:
        return json.load(file)


def _write_drivers(drivers: list[dict[str, Any]]) -> None:
    with driver_file.open("w", encoding="utf-8") as file:
        json.dump(drivers, file, ensure_ascii=False, indent=2)
        file.write("\n")


def list_drivers() -> list[dict[str, Any]]:
    return _read_drivers()


def get_driver(driver_id: int) -> dict[str, Any] | None:
    return next(
        (record for record in _read_drivers() if record["id"] == driver_id),
        None,
    )


def get_driver_by_email(email: str) -> dict[str, Any] | None:
    normalized_email = email.strip().casefold()
    return next(
        (
            record
            for record in _read_drivers()
            if record["email"].casefold() == normalized_email
        ),
        None,
    )


def create_driver(record: dict[str, Any]) -> dict[str, Any]:
    drivers = _read_drivers()
    created = {
        "id": max((item["id"] for item in drivers), default=0) + 1,
        **record,
    }
    drivers.append(created)
    _write_drivers(drivers)
    return created


def deactivate_driver(driver_id: int) -> dict[str, Any] | None:
    drivers = _read_drivers()
    record = next((item for item in drivers if item["id"] == driver_id), None)
    if record is None:
        return None
    record["active"] = False
    _write_drivers(drivers)
    return record
