import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.repositories import customer_repository, staff_repository, driver_repository
from app.schemas.customer_schemas import Customer


_TOKEN_SECRET = secrets.token_bytes(32)
_TOKEN_TTL_SECONDS = 12 * 60 * 60
_PASSWORD_ITERATIONS = 310_000
_MANAGER_ROLE = "restaurant_manager"
_ADMIN_ROLE = "admin"
_DRIVER_ROLE = "driver"
_bearer_scheme = HTTPBearer(
    scheme_name="BearerAuth",
    bearerFormat="Opaque",
    auto_error=False,
)


def hash_password(password: str) -> dict[str, str | int]:
    # Use a unique random salt for each password before deriving the hash.
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _PASSWORD_ITERATIONS
    )
    return {
        "password_salt": base64.urlsafe_b64encode(salt).decode("ascii"),
        "password_hash": base64.urlsafe_b64encode(digest).decode("ascii"),
        "password_iterations": _PASSWORD_ITERATIONS,
    }


def verify_password(password: str, customer: dict[str, Any]) -> bool:
    # Derive the candidate hash with the customer's stored salt and iteration count.
    salt = base64.urlsafe_b64decode(customer["password_salt"])
    expected = base64.urlsafe_b64decode(customer["password_hash"])
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        customer["password_iterations"],
    )
    return hmac.compare_digest(digest, expected)


def create_access_token(subject: int | str, role: str) -> str:
    # Encode a short-lived bearer payload and sign it with the server secret.
    payload = json.dumps(
        {"sub": subject, "role": role, "exp": int(time.time()) + _TOKEN_TTL_SECONDS},
        separators=(",", ":"),
    ).encode("utf-8")
    encoded_payload = base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")
    signature = hmac.new(
        _TOKEN_SECRET, encoded_payload.encode("ascii"), hashlib.sha256
    ).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    return f"{encoded_payload}.{encoded_signature}"


def _admin_credentials() -> tuple[str, str]:
    email = os.getenv("ORDER_ADMIN_EMAIL", "").strip().casefold()
    password = os.getenv("ORDER_ADMIN_PASSWORD", "")
    if not email or not password:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Administrator login is not configured",
        )
    return email, password


def authenticate_manager(email: str, password: str) -> str:
    staff = staff_repository.get_staff_by_email(email)
    if (
        staff is None
        or staff["role"] != _MANAGER_ROLE
        or not staff["active"]
        or not verify_password(password, staff)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return create_access_token(staff["email"], _MANAGER_ROLE)


def authenticate_admin(email: str, password: str) -> str:
    configured_email, configured_password = _admin_credentials()
    email_matches = hmac.compare_digest(email.strip().casefold(), configured_email)
    password_matches = hmac.compare_digest(password, configured_password)
    if not (email_matches and password_matches):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return create_access_token(configured_email, _ADMIN_ROLE)


def authenticate_driver(email: str, password: str) -> str:
    staff = driver_repository.get_driver_by_email(email)
    if (
        staff is None
        or staff["role"] != _DRIVER_ROLE
        or not staff["active"]
        or not verify_password(password, staff)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return create_access_token(staff["email"], _DRIVER_ROLE)


def _decode_access_token(token: str) -> dict[str, Any]:
    try:
        # Verify the signature before trusting any claims in the payload.
        encoded_payload, encoded_signature = token.split(".", maxsplit=1)
        signature = base64.urlsafe_b64decode(
            encoded_signature + "=" * (-len(encoded_signature) % 4)
        )
        expected_signature = hmac.new(
            _TOKEN_SECRET, encoded_payload.encode("ascii"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(signature, expected_signature):
            raise ValueError("Invalid token signature")
        payload = base64.urlsafe_b64decode(
            encoded_payload + "=" * (-len(encoded_payload) % 4)
        )
        claims = json.loads(payload)
        if claims["exp"] <= time.time():
            raise ValueError("Expired token")
        return claims
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error


def get_current_customer(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> Customer:
    # Require a valid customer bearer token and an available matching account.
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    claims = _decode_access_token(credentials.credentials)
    if claims.get("role") != "customer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer role required",
        )
    customer = customer_repository.get_customer(claims["sub"])
    if (
        customer is None
        or not customer["active"]
        or customer["role"] != claims["role"]
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Customer account is unavailable",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Customer.model_validate(customer)


def get_current_manager(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    claims = _decode_access_token(credentials.credentials)
    role = claims.get("role")
    if role == _ADMIN_ROLE:
        configured_email, _ = _admin_credentials()
        if claims.get("sub") != configured_email:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Restaurant manager role required",
            )
        return configured_email
    if role != _MANAGER_ROLE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restaurant manager role required",
        )
    staff = staff_repository.get_staff_by_email(str(claims.get("sub", "")))
    if (
        staff is None
        or not staff["active"]
        or staff["role"] != _MANAGER_ROLE
        or claims.get("sub") != staff["email"]
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restaurant manager role required",
        )
    return staff["email"]


def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    claims = _decode_access_token(credentials.credentials)
    if claims.get("role") != _ADMIN_ROLE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role required",
        )
    configured_email, _ = _admin_credentials()
    if claims.get("sub") != configured_email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role required",
        )
    return configured_email


def get_current_driver(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    claims = _decode_access_token(credentials.credentials)
    if claims.get("role") != _DRIVER_ROLE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver role required",
        )
    driver = driver_repository.get_driver_by_email(str(claims.get("sub", "")))
    if (
        driver is None
        or not driver["active"]
        or driver["role"] != _DRIVER_ROLE
        or claims.get("sub") != driver["email"]
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver role required",
        )
    return driver["email"]


def get_current_admin_or_driver(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    claims = _decode_access_token(credentials.credentials)
    role = claims.get("role")
    subject = str(claims.get("sub", ""))

    if role == _ADMIN_ROLE:
        configured_email, _ = _admin_credentials()
        if subject == configured_email:
            return configured_email
    elif role == _DRIVER_ROLE:
        driver = driver_repository.get_driver_by_email(subject)
        if (
            driver is not None
            and driver["active"]
            and driver["role"] == _DRIVER_ROLE
            and subject == driver["email"]
        ):
            return driver["email"]

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Administrator or driver role required",
    )