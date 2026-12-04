from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth import authenticate_admin, get_current_admin
from app.services import staff_service
from app.schemas.customer_schemas import CustomerLogin
from app.schemas.staff_schemas import Staff, StaffAuthToken, StaffCreate


router = APIRouter(tags=["staff"])


@router.post(
    "/admin/login",
    response_model=StaffAuthToken,
    summary="Sign in with the configured administrator account",
    responses={
        401: {"description": "Invalid administrator credentials"},
        503: {"description": "Administrator credentials are not configured"},
    },
)
def login_admin(credentials: CustomerLogin) -> StaffAuthToken:
    token = authenticate_admin(credentials.email, credentials.password)
    return StaffAuthToken(access_token=token, role="admin")


@router.get(
    "/admin/staff",
    response_model=list[Staff],
    summary="List restaurant manager accounts",
    responses={401: {"description": "Authentication required"}, 403: {"description": "Administrator role required"}},
)
def read_staff(_: str = Depends(get_current_admin)) -> list[Staff]:
    return staff_service.list_staff()


@router.post(
    "/admin/staff",
    response_model=Staff,
    status_code=status.HTTP_201_CREATED,
    summary="Create a restaurant manager account",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator role required"},
        409: {"description": "Staff email already exists"},
    },
)
def create_manager(
    staff: StaffCreate,
    _: str = Depends(get_current_admin),
) -> Staff:
    try:
        return staff_service.create_manager(staff)
    except staff_service.StaffError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error


@router.delete(
    "/admin/staff/{staff_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate a restaurant manager account",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator role required"},
        404: {"description": "Manager account not found"},
    },
)
def deactivate_manager(
    staff_id: int,
    _: str = Depends(get_current_admin),
) -> Response:
    try:
        staff_service.deactivate_manager(staff_id)
    except staff_service.StaffError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)
