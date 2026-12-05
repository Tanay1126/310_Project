from app.repositories.menu_repository import(
    create_item as save_item,
    read_categories,
    read_items,
    read_menus,
    update_item as save_item_update,
)

from app.schemas.menu_schemas import(
    Menu,
    MenuCategory,
    MenuItem,
    MenuItemCreate,
    MenuItemUpdate,
)

from app.services.restaurant_service import(
    get_restaurant
)


def get_menus(restaurant_id: int) -> list[Menu]:
    # Process: restaurant -> menu -> category -> item IDs.
    menus = [Menu.model_validate(menu) for menu in read_menus() if menu["restaurant_id"] == restaurant_id]

    menu_ids = [menu.id for menu in menus]
    menu_categories = [MenuCategory.model_validate(category) for category in read_categories() if category["menu_id"] in menu_ids]
    category_ids = [categories.id for categories in menu_categories]
    menu_items = [MenuItem.model_validate(item) for item in read_items() if item["category_id"] in category_ids]

    # Attach each item's records to its category, then each category to menu.
    for category in menu_categories:
        category.items = [item for item in menu_items if item.category_id == category.id]

    for menu in menus:
        menu.categories = [category for category in menu_categories if category.menu_id == menu.id]

    return menus


def get_menu(restaurant_id: int, menu_id: int) -> Menu | None:
    return next(
        (menu for menu in get_menus(restaurant_id) if menu.id == menu_id),
        None,
    )


def get_menu_items(restaurant_id: int, menu_id: int | None = None) -> list[MenuItem]:
    menus = get_menus(restaurant_id)
    if menu_id is not None:
        menus = [menu for menu in menus if menu.id == menu_id]
    category_ids = {
        category.id
        for menu in menus
        for category in menu.categories or []
    }
    return [
        MenuItem.model_validate(item)
        for item in read_items()
        if item["category_id"] in category_ids
    ]


def get_menu_item(restaurant_id: int, item_id: int) -> MenuItem | None:
    return next(
        (item for item in get_menu_items(restaurant_id) if item.id == item_id),
        None,
    )


def get_menu_item_context(item_id: int) -> tuple[MenuItem, int] | None:
    record = next((item for item in read_items() if item["id"] == item_id), None)
    if record is None:
        return None
    category = next(
        (
            category
            for category in read_categories()
            if category["id"] == record["category_id"]
        ),
        None,
    )
    if category is None:
        return None
    menu = next(
        (menu for menu in read_menus() if menu["id"] == category["menu_id"]),
        None,
    )
    if menu is None or get_restaurant(menu["restaurant_id"]) is None:
        return None
    return MenuItem.model_validate(record), menu["restaurant_id"]


def create_menu_item(restaurant_id: int, item: MenuItemCreate) -> MenuItem | None:
    category = next(
        (category for category in read_categories() if category["id"] == item.category_id),
        None,
    )
    if category is None or get_menu(restaurant_id, category["menu_id"]) is None:
        return None
    return MenuItem.model_validate(save_item(item.model_dump()))


def update_menu_item(
    restaurant_id: int, item_id: int, item: MenuItemUpdate
) -> MenuItem | None:
    if get_menu_item(restaurant_id, item_id) is None:
        return None
    changes = item.model_dump(exclude_unset=True)
    category_id = changes.get("category_id")
    if category_id is not None:
        category = next(
            (record for record in read_categories() if record["id"] == category_id),
            None,
        )
        if category is None or get_menu(restaurant_id, category["menu_id"]) is None:
            return None
    record = save_item_update(item_id, changes)
    return MenuItem.model_validate(record) if record is not None else None