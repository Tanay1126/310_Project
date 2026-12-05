from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth import get_current_customer
from app.schemas.cart_schemas import(
    Cart,
    CartItemRequest,
    CartItemUpdate,
    Order,
)
from app.schemas.customer_schemas import(
    Customer
)
from app.schemas.delivery_schemas import CustomerDeliveryProgress
from app.services import cart_service

router = APIRouter(prefix="/customers", tags=["customers"])

def _handle_workflow_error(error: cart_service.WorkflowError) -> HTTPException:
    # Translate service workflow failures into consistent API responses.
    return HTTPException(status_code=error.status_code, detail=str(error))


@router.get(
    "/me/cart",
    response_model=Cart,
    summary="Get or create the active cart",
    responses={401: {"description": "Authentication required"}},
)
def read_cart(customer: Customer = Depends(get_current_customer)) -> Cart:
    # The service creates the customer's active cart when it does not exist.
    return cart_service.get_cart(customer.id)


@router.post(
    "/me/cart/items",
    response_model=Cart,
    summary="Add a menu item to the active cart",
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Menu item not found"},
        422: {"description": "Input validation failed"},
        409: {"description": "Item unavailable or cart belongs to another restaurant"},
    },
)
def add_cart_item(
    item: CartItemRequest,
    customer: Customer = Depends(get_current_customer),
) -> Cart:
    try:
        return cart_service.add_cart_item(
            customer.id, item.item_id, item.quantity
        )
    except cart_service.WorkflowError as error:
        raise _handle_workflow_error(error) from error


@router.patch(
    "/me/cart/items/{item_id}",
    response_model=Cart,
    summary="Change a cart item quantity",
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Cart item not found"},
        422: {"description": "Input validation failed"},
    },
)
def edit_cart_item(
    item_id: int,
    changes: CartItemUpdate,
    customer: Customer = Depends(get_current_customer),
) -> Cart:
    try:
        return cart_service.update_cart_item(
            customer.id, item_id, changes.quantity
        )
    except cart_service.WorkflowError as error:
        raise _handle_workflow_error(error) from error


@router.delete(
    "/me/cart/items/{item_id}",
    response_model=Cart,
    summary="Remove a cart item",
    responses={401: {"description": "Authentication required"}, 404: {"description": "Cart item not found"}},
)
def delete_cart_item(
    item_id: int,
    customer: Customer = Depends(get_current_customer),
) -> Cart:
    try:
        return cart_service.remove_cart_item(customer.id, item_id)
    except cart_service.WorkflowError as error:
        raise _handle_workflow_error(error) from error


@router.delete(
    "/me/cart",
    response_model=Cart,
    summary="Clear the active cart",
    responses={401: {"description": "Authentication required"}},
)
def delete_cart(customer: Customer = Depends(get_current_customer)) -> Cart:
    return cart_service.clear_cart(customer.id)


@router.post(
    "/me/checkout",
    response_model=Order,
    status_code=status.HTTP_201_CREATED,
    summary="Validate the cart and create an order",
    description=(
        "Revalidates the customer, current menu availability, and current prices. "
        "Automatically assigns an active driver and creates a delivery. "
        "The cart is cleared only after the order and delivery are persisted."
    ),
    responses={
        401: {"description": "Authentication required"},
        409: {"description": "Cart is empty or contains an unavailable item"},
    },
)
def create_order(
    customer: Customer = Depends(get_current_customer),
) -> Order:
    # Checkout revalidates the cart and only clears it after order persistence.
    try:
        return cart_service.checkout(customer)
    except cart_service.WorkflowError as error:
        raise _handle_workflow_error(error) from error


@router.get(
    "/me/orders",
    response_model=list[Order],
    summary="List the signed-in customer's orders",
    responses={401: {"description": "Authentication required"}},
)
def read_customer_orders(
    customer: Customer = Depends(get_current_customer),
) -> list[Order]:
    return cart_service.list_customer_orders(customer.id)


@router.get(
    "/me/orders/{order_id}/delivery",
    response_model=CustomerDeliveryProgress,
    summary="Get delivery progress for one of the signed-in customer's orders",
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Order or delivery not found"},
    },
)
def read_customer_order_delivery(
    order_id: int,
    customer: Customer = Depends(get_current_customer),
) -> CustomerDeliveryProgress:
    try:
        return cart_service.get_customer_delivery_progress(customer.id, order_id)
    except cart_service.WorkflowError as error:
        raise _handle_workflow_error(error) from error


@router.get(
    "/me/orders/{order_id}",
    response_model=Order,
    summary="Get one of the signed-in customer's orders",
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Order not found"},
    },
)
def read_customer_order(
    order_id: int,
    customer: Customer = Depends(get_current_customer),
) -> Order:
    try:
        return cart_service.get_order_for_customer(customer.id, order_id)
    except cart_service.WorkflowError as error:
        raise _handle_workflow_error(error) from error


@router.post(
    "/me/orders/{order_id}/cancel",
    response_model=Order,
    summary="Cancel an eligible order",
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Order not found"},
        409: {"description": "Order is not eligible for cancellation"},
    },
)
def cancel_customer_order(
    order_id: int,
    customer: Customer = Depends(get_current_customer),
) -> Order:
    try:
        return cart_service.cancel_customer_order(customer.id, order_id)
    except cart_service.WorkflowError as error:
        raise _handle_workflow_error(error) from error
