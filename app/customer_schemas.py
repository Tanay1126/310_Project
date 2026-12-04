from typing import Literal

from pydantic import BaseModel, Field, field_validator


class CustomerCreate(BaseModel):
    # Customer input is trimmed and email addresses are normalized consistently.
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    delivery_address: str = Field(min_length=1, max_length=500)

    @field_validator("name", "email", "delivery_address")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("This field must not be blank")
        return normalized

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        email = value.casefold()
        if email.count("@") != 1 or "." not in email.rsplit("@", maxsplit=1)[-1]:
            raise ValueError("A valid email address is required")
        return email


class CustomerLogin(BaseModel):
    # Login normalization ensures email matching is case-insensitive.
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        email = value.strip().casefold()
        if email.count("@") != 1 or "." not in email.rsplit("@", maxsplit=1)[-1]:
            raise ValueError("A valid email address is required")
        return email


class CustomerUpdate(BaseModel):
    # Update fields reject null values so optional fields cannot erase data accidentally.
    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: str | None = Field(default=None, min_length=3, max_length=254)
    delivery_address: str | None = Field(default=None, min_length=1, max_length=500)

    @field_validator("name", "email", "delivery_address")
    @classmethod
    def validate_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("This field must not be null")
        normalized = value.strip()
        if not normalized:
            raise ValueError("This field must not be blank")
        return normalized

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        email = value.casefold()
        if email.count("@") != 1 or "." not in email.rsplit("@", maxsplit=1)[-1]:
            raise ValueError("A valid email address is required")
        return email


class Customer(BaseModel):
    id: int
    name: str
    email: str
    delivery_address: str
    role: str = "customer"
    active: bool = True


class AuthToken(BaseModel):
    access_token: str
    token_type: str = "bearer"
    customer: Customer


class ManagerAuthToken(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Literal["restaurant_manager"] = "restaurant_manager"