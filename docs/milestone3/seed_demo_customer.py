import os

from app.auth import hash_password, verify_password
from app.repositories import customer_repository
from app.schemas.customer_schemas import CustomerCreate


def main() -> None:
    required_variables = (
        "DEMO_CUSTOMER_NAME",
        "DEMO_CUSTOMER_EMAIL",
        "DEMO_CUSTOMER_PASSWORD",
        "DEMO_CUSTOMER_DELIVERY_ADDRESS",
    )
    missing = [name for name in required_variables if not os.getenv(name)]
    if missing:
        raise RuntimeError(
            "Missing demo customer settings: " + ", ".join(missing)
        )

    customer = CustomerCreate(
        name=os.environ["DEMO_CUSTOMER_NAME"],
        email=os.environ["DEMO_CUSTOMER_EMAIL"],
        password=os.environ["DEMO_CUSTOMER_PASSWORD"],
        delivery_address=os.environ["DEMO_CUSTOMER_DELIVERY_ADDRESS"],
    )
    existing = customer_repository.get_customer_by_email(customer.email)
    if existing is not None:
        if not existing["active"]:
            raise RuntimeError(
                "The configured demo customer already exists but is inactive"
            )
        if not verify_password(customer.password, existing):
            raise RuntimeError(
                "The configured demo customer exists with a different password"
            )
        print(f"Demo customer already exists: {customer.email}")
        return

    record = customer_repository.create_customer(
        {
            "name": customer.name,
            "email": customer.email,
            "delivery_address": customer.delivery_address,
            "role": "customer",
            "active": True,
            **hash_password(customer.password),
        }
    )
    print(f"Created demo customer: {record['email']}")


if __name__ == "__main__":
    main()
