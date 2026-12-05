from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import get_current_manager
from app.schemas.restaurant_schemas import (
    Restaurant,
    RestaurantCreate,
    RestaurantUpdate,
)
from app.services.restaurant_service import (
    create_restaurant,
    get_restaurant,
    list_restaurants,
    update_restaurant,
)

router = APIRouter(prefix="/restaurants", tags=["restaurants"])


# Customer endpoints for restaurant and menu lookups, plus restaurant creation.
@router.get(
    "/health",
    response_model=dict,
    summary="Check restaurant API health",
    description="Returns a simple health status for the restaurant API.",
)
def check_health():
    return {"status": "healthy"}


@router.get(
    "/",
    response_model=list[Restaurant],
    summary="Search and filter restaurants",
    description="Returns restaurants matching the provided text, cuisine, and rating filters.",
)
def read_restaurants(
    q: str | None = Query(default=None, description="Text to match in name, cuisine, or description."),
    cuisine: str | None = Query(default=None, description="Cuisine name or partial cuisine text."),
    min_rating: float | None = Query(default=None, ge=0, le=5, description="Minimum restaurant rating."),
    max_rating: float | None = Query(default=None, ge=0, le=5, description="Maximum restaurant rating."),
) -> list[Restaurant]:
    return list_restaurants(q, cuisine, min_rating, max_rating)


# Accepts validated restaurant details & returns record with  HTTP 201.
@router.post(
    "/",
    response_model=Restaurant,
    status_code=status.HTTP_201_CREATED,
    summary="Create a restaurant",
    description="Validates and persists a restaurant, then returns its assigned ID.",
)
def add_restaurant(
    restaurant: RestaurantCreate,
    _: str = Depends(get_current_manager),
) -> Restaurant:
    return create_restaurant(restaurant)


@router.get(
    "/{id}",
    response_model=Restaurant,
    summary="Get restaurant details",
    responses={404: {"description": "Restaurant not found"}},
)
def read_restaurant(id: int) -> Restaurant:
    restaurant = get_restaurant(id)
    if restaurant is None:
        # A missing ID is a not-found response rather than empty restaurant.
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return restaurant


@router.put(
    "/{id}",
    response_model=Restaurant,
    summary="Replace restaurant details",
    responses={404: {"description": "Restaurant not found"}},
)
@router.patch(
    "/{id}",
    response_model=Restaurant,
    summary="Update restaurant details",
    responses={404: {"description": "Restaurant not found"}},
)
def edit_restaurant(
    id: int,
    changes: RestaurantUpdate,
    _: str = Depends(get_current_manager),
) -> Restaurant:
    restaurant = update_restaurant(id, changes)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return restaurant
