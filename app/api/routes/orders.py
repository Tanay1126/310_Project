from fastapi import APIRouter, Depends, HTTPException

from app.auth import authenticate_manager, get_current_manager
from app.schemas.cart_schemas import Order, OrderStatusUpdate
from app.schemas.customer_schemas import CustomerLogin
from app.services import cart_service
from app.schemas.staff_schemas import StaffAuthToken


router = APIRouter(tags=["orders"])


@router.post(
    "/manager/login",
    response_model=StaffAuthToken,
    summary="Sign in with a restaurant manager account",
    responses={
        401: {"description": "Invalid manager credentials"},
        503: {"description": "Manager credentials are not configured"},
    },
)
def login_manager(credentials: CustomerLogin) -> StaffAuthToken:
    token = authenticate_manager(credentials.email, credentials.password)
    return StaffAuthToken(access_token=token, role="restaurant_manager")


@router.get(
    "/orders",
    response_model=list[Order],
    summary="List orders for the restaurant manager",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Restaurant manager role required"},
    },
)
def list_orders(_: str = Depends(get_current_manager)) -> list[Order]:
    return cart_service.list_orders()


@router.get(
    "/orders/{order_id}",
    response_model=Order,
    summary="Get an order for the restaurant manager",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Restaurant manager role required"},
        404: {"description": "Order not found"},
    },
)
def read_order(
    order_id: int,
    _: str = Depends(get_current_manager),
) -> Order:
    try:
        return cart_service.get_order(order_id)
    except cart_service.WorkflowError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error


@router.patch(
    "/orders/{order_id}/status",
    response_model=Order,
    summary="Advance an order to its next valid status",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Restaurant manager role required"},
        404: {"description": "Order not found"},
        409: {"description": "Invalid order status transition"},
    },
)
def change_order_status(
    order_id: int,
    update: OrderStatusUpdate,
    _: str = Depends(get_current_manager),
) -> Order:
    try:
        return cart_service.update_order_status(order_id, update.status)
    except cart_service.WorkflowError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error
