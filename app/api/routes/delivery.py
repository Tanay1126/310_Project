from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth import authenticate_driver, get_current_driver
from app.services import driver_service
from app.schemas.customer_schemas import CustomerLogin
from app.schemas.driver_schemas import Driver, DriverAuthToken, DriverCreate


router = APIRouter(tags = ["drivers"])


@router.post(
    "/driver/login",
    response_model = DriverAuthToken,
    summary = "Sign in with the configured driver account",
    responses = {
        401: {"description": "Invalid driver credentials"},
        503: {"description": "Driver credentials are not configured"},
    },
)
def login_driver(credentials: CustomerLogin) -> DriverAuthToken:
    token = authenticate_driver(credentials.email, credentials.password)
    return DriverAuthToken(access_token = token, role = "driver")


@router.get(
    "/driver",
    response_model = list[Driver],
    summary = "List driver accounts",
    responses = {401: {"description": "Authentication required"}, 403: {"description": "Driver role required"}},
)
def read_drivers(_: str = Depends(get_current_driver)) -> list[Driver]:
    return driver_service.list_drivers()


@router.post(
    "/driver",
    response_model = Driver,
    status_code = status.HTTP_201_CREATED,
    summary = "Create a driver account",
    responses = {
        401: {"description": "Authentication required"},
        403: {"description": "Driver role required"},
        409: {"description": "Driver email already exists"},
    },
)
def create_driver(
    driver: DriverCreate,
    _: str = Depends(get_current_driver),
) -> Driver:
    try:
        return driver_service.create_driver(driver)
    except driver_service.DriverError as error:
        raise HTTPException(
            status_code = error.status_code,
            detail = str(error),
        ) from error


@router.delete(
    "/drivers/{driver_id}",
    status_code = status.HTTP_204_NO_CONTENT,
    summary = "Deactivate a driver account",
    responses = {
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
        driver_service.deactivate_driver(driver_id)
    except driver_service.DriverError as error:
        raise HTTPException(
            status_code = error.status_code,
            detail = str(error),
        ) from error
    return Response(status_code = status.HTTP_204_NO_CONTENT)
