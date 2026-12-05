from typing import Any

from app.auth import hash_password
from app.repositories import staff_repository
from app.schemas.staff_schemas import Staff, StaffCreate


class StaffError(Exception):
    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


def list_staff() -> list[Staff]:
    return [
        Staff.model_validate(record)
        for record in staff_repository.list_staff()
        if record["role"] == "restaurant_manager"
    ]


def create_manager(staff: StaffCreate) -> Staff:
    if staff_repository.get_staff_by_email(staff.email) is not None:
        raise StaffError("A staff account with this email already exists", 409)

    credentials: dict[str, Any] = hash_password(staff.password)
    record = staff_repository.create_staff(
        {
            "name": staff.name,
            "email": staff.email,
            "role": "restaurant_manager",
            "active": True,
            **credentials,
        }
    )
    return Staff.model_validate(record)


def deactivate_manager(staff_id: int) -> None:
    record = staff_repository.get_staff(staff_id)
    if record is None or record["role"] != "restaurant_manager":
        raise StaffError("Manager account not found", 404)
    if not record["active"]:
        return
    staff_repository.deactivate_staff(staff_id)
