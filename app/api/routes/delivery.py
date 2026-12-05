from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth import (
    authenticate_driver,
    get_current_admin_or_driver,
    get_current_driver,
)
from app.services import delivery_service
from app.repositories import driver_repository, delivery_repository
from app.schemas.customer_schemas import CustomerLogin
from app.schemas.driver_schemas import Driver, DriverAuthToken, DriverCreate
from app.schemas.delivery_schemas import Delivery, DeliveryCreate, DeliveryStatusUpdate


router = APIRouter(tags=["drivers"])


@router.post(
    "/drivers/login",
    response_model=DriverAuthToken,
    summary="Sign in to a driver account",
    responses={
        401: {"description": "Invalid driver credentials"},
    },
)
def login_driver(credentials: CustomerLogin) -> DriverAuthToken:
    token = authenticate_driver(credentials.email, credentials.password)
    return DriverAuthToken(access_token = token, role = "driver")


@router.get(
    "/drivers",
    response_model=list[Driver],
    summary="List driver accounts",
    responses={401: {"description": "Authentication required"}, 403: {"description": "Driver role required"}},
)
def read_drivers(_: str = Depends(get_current_driver)) -> list[Driver]:
    return delivery_service.list_drivers()


@router.post(
    "/drivers",
    response_model=Driver,
    status_code=status.HTTP_201_CREATED,
    summary="Create a driver account",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator or driver role required"},
        409: {"description": "Driver email already exists"},
    },
)
def create_driver(
    driver: DriverCreate,
    _: str = Depends(get_current_admin_or_driver),
) -> Driver:
    try:
        return delivery_service.create_driver(driver)
    except delivery_service.WorkflowError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error


@router.delete(
    "/drivers/{driver_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate a driver account",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Driver role required"},
        404: {"description": "Driver account not found"},
    },
)
def deactivate_driver(
    driver_id: int,
    _: str = Depends(get_current_driver),
) -> Response:
    try:
        delivery_service.deactivate_driver(driver_id)
    except delivery_service.WorkflowError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/deliveries",
    response_model=Delivery,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new delivery",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Driver role required"},
        404: {"description": "Order not found"},
        409: {"description": "Invalid delivery status"},
    },
)
def create_delivery(
    delivery: DeliveryCreate,
    _: str = Depends(get_current_driver),
) -> Delivery:
    try:
        return delivery_service.create_delivery(delivery)
    except delivery_service.WorkflowError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error


@router.get(
    "/deliveries",
    response_model=list[Delivery],
    summary="Get all deliveries",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Driver role required"},
        404: {"description": "Delivery not found"},
    },
)
def read_deliveries(_: str = Depends(get_current_driver)) -> list[Delivery]:
    return [Delivery.model_validate(delivery) for delivery in delivery_repository.list_deliveries()]


@router.get(
    "/deliveries/me",
    response_model=list[Delivery],
    summary="Get all deliveries assigned to the current driver",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Driver role required"},
    },
)
def read_my_deliveries(current_driver: str = Depends(get_current_driver)) -> list[Delivery]:
    driver = driver_repository.get_driver_by_email(current_driver)
    if driver is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver not found",
        )
    return [Delivery.model_validate(delivery) for delivery in delivery_repository.list_delivery_by_driver_id(driver["id"])]


@router.get(
    "/deliveries/{delivery_id}",
    response_model=Delivery,
    summary="Get a delivery by ID",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Driver role required"},
        404: {"description": "Delivery not found"},
    },
)
def read_delivery(
    delivery_id: int,
    _: str = Depends(get_current_driver),
) -> Delivery:
    delivery = delivery_repository.get_delivery(delivery_id)
    if delivery is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Delivery not found",
        )
    return Delivery.model_validate(delivery)


@router.patch(
    "/deliveries/{delivery_id}/assign/{driver_id}",
    response_model=Delivery,
    summary="Assign a driver to a delivery",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Driver role required"},
        404: {"description": "Delivery not found"},
        409: {"description": "Invalid delivery status update"},
    },
)
def assign_driver_to_delivery(
    delivery_id: int,
    driver_id: int,
    _: str = Depends(get_current_driver),
) -> Delivery:
    try:
        return delivery_service.assign_driver(delivery_id, driver_id)
    except delivery_service.WorkflowError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error


@router.patch(
    "/deliveries/{delivery_id}/status",
    response_model=Delivery,
    summary="Update the status of a delivery",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Driver role required"},
        404: {"description": "Delivery not found"},
        409: {"description": "Invalid delivery status update"},
    },
)
def update_delivery_status(
    delivery_id: int,
    update: DeliveryStatusUpdate,
    current_driver: str = Depends(get_current_driver),
) -> Delivery:
    try:
        driver = driver_repository.get_driver_by_email(current_driver)
        if driver is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Driver not found",
            )
        return delivery_service.update_delivery_status(
            delivery_id, update, driver["id"]
        )
    except delivery_service.WorkflowError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error