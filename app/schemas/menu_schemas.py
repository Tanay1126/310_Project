from pydantic import BaseModel, Field, field_validator


class MenuItemCreate(BaseModel):
    category_id: int
    name: str = Field(min_length=1, max_length=100)
    price: float = Field(ge=0)
    description: str | None = None
    ingredients: list[str] | None = None
    available: bool = True
    active: bool = True


class MenuItemUpdate(BaseModel):
    category_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=100)
    price: float | None = Field(default=None, ge=0)
    description: str | None = None
    ingredients: list[str] | None = None
    available: bool | None = None
    active: bool | None = None

    @field_validator("category_id", "name", "price", "available", "active")
    @classmethod
    def required_fields_must_not_be_null(
        cls, value: int | str | float | bool | None
    ) -> int | str | float | bool | None:
        if value is None:
            raise ValueError("This field must not be null")
        return value


class MenuItem(BaseModel):
    category_id: int
    id: int
    name: str
    price: float
    description: str | None = None
    ingredients: list[str] | None = None
    available: bool = True
    active: bool = True

class MenuCategory(BaseModel):
    menu_id: int
    id: int
    name: str
    description: str | None = None
    items: list[MenuItem] | None = None    

class Menu(BaseModel):
    restaurant_id: int
    id: int
    name: str
    categories: list[MenuCategory] | None = None