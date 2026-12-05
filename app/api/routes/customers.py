from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth import get_current_customer
from app.schemas.customer_schemas import (
    AuthToken,
    Customer,
    CustomerCreate,
    CustomerLogin,
    CustomerUpdate,
)
from app.services import customer_service
from app.services.customer_service import WorkflowError


router = APIRouter(prefix="/customers", tags=["customers"])


def _handle_workflow_error(error: WorkflowError) -> HTTPException:
    # Translate service workflow failures into consistent API responses.
    return HTTPException(status_code=error.status_code, detail=str(error))


@router.post(
    "/",
    response_model=Customer,
    status_code=status.HTTP_201_CREATED,
    summary="Register a customer account",
    description="Creates an active customer account. Passwords are stored as salted PBKDF2 hashes.",
    responses={
        422: {"description": "Input validation failed"},
        409: {"description": "Email address is already registered"},
    },
)
def register_customer(customer: CustomerCreate) -> Customer:
    # Delegate account creation and return a public customer representation.
    try:
        return customer_service.register_customer(customer)
    except WorkflowError as error:
        raise _handle_workflow_error(error) from error


@router.post(
    "/login",
    response_model=AuthToken,
    summary="Sign in a customer",
    description="Returns a short-lived bearer token for protected customer operations.",
    responses={
        422: {"description": "Input validation failed"},
        401: {"description": "Invalid email or password"},
    },
)
def login_customer(credentials: CustomerLogin) -> AuthToken:
    # A successful sign-in returns both the bearer token and customer identity.
    try:
        token, customer = customer_service.sign_in(
            credentials.email, credentials.password
        )
    except WorkflowError as error:
        raise _handle_workflow_error(error) from error
    return AuthToken(access_token=token, customer=customer)


@router.get(
    "/me",
    response_model=Customer,
    summary="Get the signed-in customer",
    responses={401: {"description": "Authentication required"}},
)
def read_customer(customer: Customer = Depends(get_current_customer)) -> Customer:
    return customer


@router.patch(
    "/me",
    response_model=Customer,
    summary="Update customer information",
    responses={
        401: {"description": "Authentication required"},
        422: {"description": "Input validation failed"},
        409: {"description": "Email address is already registered"},
    },
)
def edit_customer(
    changes: CustomerUpdate,
    customer: Customer = Depends(get_current_customer),
) -> Customer:
    try:
        return customer_service.update_customer(customer.id, changes)
    except WorkflowError as error:
        raise _handle_workflow_error(error) from error


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate the signed-in customer",
    responses={401: {"description": "Authentication required"}},
)
def deactivate_customer(customer: Customer = Depends(get_current_customer)) -> Response:
    customer_service.deactivate_customer(customer.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)