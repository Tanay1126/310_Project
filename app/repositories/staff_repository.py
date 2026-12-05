from pathlib import Path
from typing import Any

from app.repositories.json_store import read_records, write_records


DATA_DIR = Path(__file__).resolve().parents[2] / "data"
staff_file = DATA_DIR / "staff.json"


def _read_staff() -> list[dict[str, Any]]:
    return read_records(staff_file)


def _write_staff(staff: list[dict[str, Any]]) -> None:
    write_records(staff_file, staff)


def list_staff() -> list[dict[str, Any]]:
    return _read_staff()


def get_staff(staff_id: int) -> dict[str, Any] | None:
    return next(
        (record for record in _read_staff() if record["id"] == staff_id),
        None,
    )


def get_staff_by_email(email: str) -> dict[str, Any] | None:
    normalized_email = email.strip().casefold()
    return next(
        (
            record
            for record in _read_staff()
            if record["email"].casefold() == normalized_email
        ),
        None,
    )


def create_staff(record: dict[str, Any]) -> dict[str, Any]:
    staff = _read_staff()
    created = {
        "id": max((item["id"] for item in staff), default=0) + 1,
        **record,
    }
    staff.append(created)
    _write_staff(staff)
    return created


def deactivate_staff(staff_id: int) -> dict[str, Any] | None:
    staff = _read_staff()
    record = next((item for item in staff if item["id"] == staff_id), None)
    if record is None:
        return None
    record["active"] = False
    _write_staff(staff)
    return record
