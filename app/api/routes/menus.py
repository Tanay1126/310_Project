from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import get_current_manager
from app.schemas.menu_schemas import (
    Menu,
    MenuItem,
    MenuItemCreate,
    MenuItemUpdate,
)

from app.services.menu_service import(
    create_menu_item,
    get_menu,
    get_menu_item,
    get_menu_items,
    get_menus,
    update_menu_item,
)

from app.services.restaurant_service import (
    get_restaurant,
)

router = APIRouter(prefix="/restaurants", tags=["restaurants"])

@router.get(
    "/{id}/menus",
    response_model=list[Menu],
    summary="List a restaurant's menus",
    responses={404: {"description": "Restaurant has no menus"}},
)
def read_menus(id: int) -> list[Menu]:
    menus = get_menus(id)
    if not menus:
        raise HTTPException(status_code=404, detail="Menus not found")
    return menus


@router.get(
    "/{restaurant_id}/menus/{menu_id}",
    response_model=Menu,
    summary="Get a menu and its categories and items",
    responses={404: {"description": "Menu not found for this restaurant"}},
)
def read_menu(restaurant_id: int, menu_id: int) -> Menu:
    menu = get_menu(restaurant_id, menu_id)
    if menu is None:
        raise HTTPException(status_code=404, detail="Menu not found")
    return menu


@router.get(
    "/{restaurant_id}/menus/{menu_id}/items",
    response_model=list[MenuItem],
    summary="List items on a menu",
    responses={404: {"description": "Menu not found for this restaurant"}},
)
def read_menu_items(restaurant_id: int, menu_id: int) -> list[MenuItem]:
    if get_menu(restaurant_id, menu_id) is None:
        raise HTTPException(status_code=404, detail="Menu not found")
    return get_menu_items(restaurant_id, menu_id)


@router.get(
    "/{restaurant_id}/menu-items",
    response_model=list[MenuItem],
    summary="List all menu items for a restaurant",
    responses={404: {"description": "Restaurant not found"}},
)
def read_restaurant_menu_items(restaurant_id: int) -> list[MenuItem]:
    if get_restaurant(restaurant_id) is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return get_menu_items(restaurant_id)


@router.post(
    "/{restaurant_id}/menu-items",
    response_model=MenuItem,
    status_code=status.HTTP_201_CREATED,
    summary="Create a menu item",
    description="Adds an item to a category belonging to this restaurant.",
    responses={404: {"description": "Restaurant or menu category not found"}},
)
def add_menu_item(
    restaurant_id: int,
    item: MenuItemCreate,
    _: str = Depends(get_current_manager),
) -> MenuItem:
    if get_restaurant(restaurant_id) is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    created_item = create_menu_item(restaurant_id, item)
    if created_item is None:
        raise HTTPException(status_code=404, detail="Menu category not found")
    return created_item


@router.get(
    "/{restaurant_id}/menu-items/{item_id}",
    response_model=MenuItem,
    summary="Get a menu item",
    responses={404: {"description": "Menu item not found for this restaurant"}},
)
def read_menu_item(restaurant_id: int, item_id: int) -> MenuItem:
    item = get_menu_item(restaurant_id, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Menu item not found")
    return item


@router.put(
    "/{restaurant_id}/menu-items/{item_id}",
    response_model=MenuItem,
    summary="Replace a menu item",
    description="Updates item details, price, availability, or active status.",
    responses={404: {"description": "Menu item or menu category not found"}},
)
@router.patch(
    "/{restaurant_id}/menu-items/{item_id}",
    response_model=MenuItem,
    summary="Update a menu item",
    description="Updates item details, price, availability, or active status.",
    responses={404: {"description": "Menu item or menu category not found"}},
)
def edit_menu_item(
    restaurant_id: int,
    item_id: int,
    changes: MenuItemUpdate,
    _: str = Depends(get_current_manager),
) -> MenuItem:
    item = update_menu_item(restaurant_id, item_id, changes)
    if item is None:
        raise HTTPException(status_code=404, detail="Menu item or category not found")
    return item