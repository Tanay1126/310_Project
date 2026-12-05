from app.repositories.restaurant_repository import (
    create_restaurant as save_restaurant,
    read_restaurants,
    update_restaurant as save_restaurant_update,
)
from app.schemas.restaurant_schemas import (
    Restaurant,
    RestaurantCreate,
    RestaurantUpdate,
)


def list_restaurants(
    q: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    max_rating: float | None = None,
) -> list[Restaurant]:
    # Convert repository dictionaries into validated API models.
    restaurants = [Restaurant.model_validate(record) for record in read_restaurants()]
    if q:
        query = q.casefold()
        restaurants = [
            restaurant
            for restaurant in restaurants
            if any(
                query in (value or "").casefold()
                for value in (restaurant.name, restaurant.cuisine, restaurant.description)
            )
        ]
    if cuisine:
        cuisine_filter = cuisine.casefold()
        restaurants = [
            restaurant
            for restaurant in restaurants
            if cuisine_filter in (restaurant.cuisine or "").casefold()
        ]
    if min_rating is not None:
        restaurants = [
            restaurant
            for restaurant in restaurants
            if restaurant.rating is not None and restaurant.rating >= min_rating
        ]
    if max_rating is not None:
        restaurants = [
            restaurant
            for restaurant in restaurants
            if restaurant.rating is not None and restaurant.rating <= max_rating
        ]
    return restaurants


def get_restaurant(restaurant_id: int) -> Restaurant | None:
    # Return None when the ID is unknown so the route responds 404.
    return next(
        (restaurant for restaurant in list_restaurants() if restaurant.id == restaurant_id),
        None,
    )


def create_restaurant(restaurant: RestaurantCreate) -> Restaurant:
    record = save_restaurant(restaurant.model_dump(exclude_none=True))
    return Restaurant.model_validate(record)


def update_restaurant(
    restaurant_id: int, restaurant: RestaurantUpdate
) -> Restaurant | None:
    record = save_restaurant_update(
        restaurant_id,
        restaurant.model_dump(exclude_unset=True),
    )
    return Restaurant.model_validate(record) if record is not None else None
