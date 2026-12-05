from typing import Literal

from pydantic import BaseModel, Field, field_validator


class StaffCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name", "email", mode = "before")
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


class Staff(BaseModel):
    id: int
    name: str
    email: str
    role: Literal["restaurant_manager"]
    active: bool = True


class StaffAuthToken(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Literal["admin", "restaurant_manager"]
