from typing import Any

from app.auth import create_access_token, hash_password, verify_password
from app.repositories import customer_repository
from app.schemas.customer_schemas import (
    Customer,
    CustomerCreate,
    CustomerUpdate,
)
from app.services.menu_service import get_menu_item_context


class WorkflowError(Exception):
    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


def _public_customer(record: dict[str, Any]) -> Customer:
    # Password fields are repository data and must not appear in API responses.
    return Customer.model_validate(
        {key: value for key, value in record.items() if not key.startswith("password_")}
    )


def register_customer(customer: CustomerCreate) -> Customer:
    # Reject duplicate emails before hashing and saving a new customer.
    if customer_repository.get_customer_by_email(customer.email) is not None:
        raise WorkflowError("An account with this email already exists", 409)
    password_fields = hash_password(customer.password)
    record = customer_repository.create_customer(
        {
            "name": customer.name,
            "email": customer.email,
            "delivery_address": customer.delivery_address,
            "role": "customer",
            "active": True,
            **password_fields,
        }
    )
    return _public_customer(record)


def sign_in(email: str, password: str) -> tuple[str, Customer]:
    # Authentication requires an active account and a matching password hash.
    record = customer_repository.get_customer_by_email(email)
    if (
        record is None
        or not record["active"]
        or not verify_password(password, record)
    ):
        raise WorkflowError("Invalid email or password", 401)
    customer = _public_customer(record)
    return create_access_token(customer.id, customer.role), customer


def update_customer(
    customer_id: int, changes: CustomerUpdate
) -> Customer:
    # Only fields explicitly supplied in the update should be persisted.
    fields = changes.model_dump(exclude_unset=True)
    if "email" in fields:
        existing = customer_repository.get_customer_by_email(fields["email"])
        if existing is not None and existing["id"] != customer_id:
            raise WorkflowError("An account with this email already exists", 409)
    record = customer_repository.update_customer(customer_id, fields)
    if record is None:
        raise WorkflowError("Customer not found", 404)
    return _public_customer(record)


def deactivate_customer(customer_id: int) -> None:
    # Deactivation preserves the account record while preventing future sign-in.
    record = customer_repository.update_customer(customer_id, {"active": False})
    if record is None:
        raise WorkflowError("Customer not found", 404)