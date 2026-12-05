from typing import Any

from app.auth import hash_password
from app.repositories import driver_repository
from app.schemas.driver_schemas import Driver, DriverCreate


class DriverError(Exception):
    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


def list_drivers() -> list[Driver]:
    return [
        Driver.model_validate(record)
        for record in driver_repository.list_drivers()
    ]


def create_driver(driver: DriverCreate) -> Driver:
    if driver_repository.get_driver_by_email(driver.email) is not None:
        raise DriverError("A driver account with this email already exists", 409)

    credentials: dict[str, Any] = hash_password(driver.password)
    record = driver_repository.create_driver(
        {
            "name": driver.name,
            "email": driver.email,
            "role": "driver",
            "active": True,
            **credentials,
        }
    )
    return Driver.model_validate(record)


def deactivate_driver(driver_id: int) -> None:
    record = driver_repository.get_driver(driver_id)
    if record is None or record["role"] != "driver":
        raise DriverError("Driver account not found", 404)
    if not record["active"]:
        return
    driver_repository.deactivate_driver(driver_id)
