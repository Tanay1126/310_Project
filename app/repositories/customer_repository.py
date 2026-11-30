import json
from pathlib import Path
from typing import Any


DATA_DIR = Path(__file__).resolve().parents[2] / "data"
customer_file = DATA_DIR / "customers.json"


def _read_records(data_file: Path) -> list[dict[str, Any]]:
    with data_file.open(encoding="utf-8") as file:
        return json.load(file)


def _write_records(data_file: Path, records: list[dict[str, Any]]) -> None:
    with data_file.open("w", encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False, indent=2)
        file.write("\n")


def read_customers() -> list[dict[str, Any]]:
    return _read_records(customer_file)


def get_customer(customer_id: int) -> dict[str, Any] | None:
    return next(
        (record for record in read_customers() if record["id"] == customer_id),
        None,
    )


def get_customer_by_email(email: str) -> dict[str, Any] | None:
    return next(
        (record for record in read_customers() if record["email"] == email),
        None,
    )


def create_customer(record: dict[str, Any]) -> dict[str, Any]:
    customers = read_customers()
    customer = {
        "id": max((record["id"] for record in customers), default=0) + 1,
        **record,
    }
    customers.append(customer)
    _write_records(customer_file, customers)
    return customer


def update_customer(
    customer_id: int, changes: dict[str, Any]
) -> dict[str, Any] | None:
    customers = read_customers()
    customer = next(
        (record for record in customers if record["id"] == customer_id),
        None,
    )
    if customer is None:
        return None
    customer.update(changes)
    _write_records(customer_file, customers)
    return customer