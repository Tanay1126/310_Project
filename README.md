# COSC 310 Project

Team
Unit Test Failed

Version:
Python 3.14 or higher

Setup Instructions:
From the repository root, create and activate a virtual environment.

Windows PowerShell:

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```sh
python3.14 -m venv .venv
source .venv/bin/activate
```

Dependency installation:
From the repository root, with the virtual enviroment active:

pip install -r requirements.txt


Run the application:
From the repository root, with the virtual environment active:

python -m uvicorn app.main:app --reload


The frontend and API are available at `http://127.0.0.1:8000`. Interactive Swagger documentation is at [`/docs`](http://127.0.0.1:8000/docs).

## Docker release and demo

The Milestone 3 submission bundle, including its Dockerfiles, Compose file,
demo data, and deployment instructions, is in [docs/milestone3](docs/milestone3/README.md).
The commands below use the repository-root `compose.yaml`.

The Docker release uses separate backend and frontend images. Docker Compose
starts the FastAPI backend and an Nginx frontend, routes browser API requests to
the backend, waits for the backend health check, and bind-mounts the repository's
`data` folder so JSON data persists on the host.

Install Docker Desktop, make sure its engine is running, and run these commands
from the repository root in PowerShell:

```powershell
Copy-Item .env.example .env
docker compose config
docker compose up --build -d
docker compose ps
```

Open the frontend at `http://localhost:8080` (or the configured `FRONTEND_PORT`
in `.env`). The backend is also published directly at `http://localhost:8000`;
its API documentation is at `http://localhost:8000/docs`. The frontend proxies
backend routes, so the docs and health check are also available at
`http://localhost:8080/docs` and `http://localhost:8080/health/`.

The included `.env.example` credentials are demo-only. They configure the
administrator login and demo customer account; replace them for any non-demo
deployment. Create the demo customer in the mounted `data` folder with:

```powershell
docker compose run --rm backend python /app/docker/seed_demo_customer.py
```

Use the administrator credentials from `.env` with `/admin/login`. From
`/docs`, use the returned bearer token with `POST /admin/staff` to create a
restaurant-manager account, then sign in with that account in the frontend.
Use the demo customer credentials to sign in as a customer; customers can also
register through the frontend.

Stop the containers without deleting data:

```powershell
docker compose down
```

The host `data` folder keeps account, cart, and order data after containers stop
or are recreated. Deleting files in that folder permanently removes that data.

### Build and export the release images

Compose builds both service images:

```powershell
docker compose build
New-Item -ItemType Directory -Force release
docker save -o release/cosc310-backend.tar cosc310-backend:local
docker save -o release/cosc310-frontend.tar cosc310-frontend:local
```

Share the two `.tar` files, this repository's `compose.yaml` and `docker`
configuration directory, and the
`.env.example` with teammates. On another machine, they install Docker Desktop,
copy `.env.example` to `.env`, load the images, and start the release:

```powershell
docker load -i release/cosc310-backend.tar
docker load -i release/cosc310-frontend.tar
docker compose up -d
```

Keep the `.env` file private; the included example values are for local
demonstration only.

## API contract

The generated OpenAPI 3 contract is available at [`/openapi.json`](http://127.0.0.1:8000/openapi.json).
It includes request/response models, validation constraints, status codes, and the `BearerAuth`
HTTP bearer security scheme. Swagger UI is available at [`/docs`](http://127.0.0.1:8000/docs).

### Base and restaurant endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Serve the frontend |
| `GET` | `/health/` | Application health check |
| `GET` | `/restaurants/health` | Restaurant API health check |
| `GET` | `/restaurants/` | Search by `q`, `cuisine`, `min_rating`, or `max_rating` |
| `POST` | `/restaurants/` | Create a restaurant |
| `GET` | `/restaurants/{id}` | Get a restaurant |
| `PUT`, `PATCH` | `/restaurants/{id}` | Replace or update a restaurant |
| `GET` | `/restaurants/{id}/menus` | List menus for a restaurant |
| `GET` | `/restaurants/{restaurant_id}/menus/{menu_id}` | Get a menu |
| `GET` | `/restaurants/{restaurant_id}/menus/{menu_id}/items` | List menu items on a menu |
| `GET` | `/restaurants/{restaurant_id}/menu-items` | List all items for a restaurant |
| `POST` | `/restaurants/{restaurant_id}/menu-items` | Add a menu item; requires `category_id` |
| `GET` | `/restaurants/{restaurant_id}/menu-items/{item_id}` | Get a menu item |
| `PUT`, `PATCH` | `/restaurants/{restaurant_id}/menu-items/{item_id}` | Replace or update a menu item |

### Customer, cart, and order endpoints

| Method | Path | Authentication | Purpose |
|---|---|---|---|
| `POST` | `/customers/` | None | Register a customer; returns `201` |
| `POST` | `/customers/login` | None | Validate credentials and return an access token |
| `GET` | `/customers/me` | Bearer | Get the signed-in customer |
| `PATCH` | `/customers/me` | Bearer | Update supplied profile fields |
| `DELETE` | `/customers/me` | Bearer | Deactivate the signed-in customer; returns `204` |
| `GET` | `/customers/me/cart` | Bearer | Get or create the active cart |
| `POST` | `/customers/me/cart/items` | Bearer | Add an available item with a quantity from 1 to 99 |
| `PATCH` | `/customers/me/cart/items/{item_id}` | Bearer | Set a cart item's quantity |
| `DELETE` | `/customers/me/cart/items/{item_id}` | Bearer | Remove a cart item |
| `DELETE` | `/customers/me/cart` | Bearer | Clear the cart |
| `POST` | `/customers/me/checkout` | Bearer | Revalidate and persist the cart as an order; returns `201` |
| `GET` | `/customers/me/orders` | Bearer | List orders owned by the customer |
| `GET` | `/customers/me/orders/{order_id}` | Bearer | Get one owned order |
| `GET` | `/customers/me/orders/{order_id}/delivery` | Bearer | Get delivery status for an owned order |
| `POST` | `/customers/me/orders/{order_id}/cancel` | Bearer | Cancel an owned order while placed or confirmed |
| `POST` | `/admin/login` | None | Sign in as the configured administrator |
| `GET` | `/admin/staff` | Admin bearer | List restaurant manager accounts |
| `POST` | `/admin/staff` | Admin bearer | Create a restaurant manager account |
| `DELETE` | `/admin/staff/{staff_id}` | Admin bearer | Deactivate a restaurant manager account |
| `POST` | `/manager/login` | None | Sign in as a provisioned restaurant manager |
| `GET` | `/orders` | Manager bearer | List orders for management |
| `GET` | `/orders/{order_id}` | Manager bearer | Get an order for management |
| `PATCH` | `/orders/{order_id}/status` | Manager bearer | Advance an order through a valid lifecycle state |
| `GET` | `/reports/summary` | Manager bearer | Get restaurant revenue, popular items, and order counts by status |

### Authentication

Register and sign in, then send the returned token in subsequent requests:

```powershell
$session = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/customers/login" `
  -ContentType "application/json" `
  -Body '{"email":"customer@example.com","password":"CorrectHorse123"}'

$headers = @{ Authorization = "Bearer $($session.access_token)" }
Invoke-RestMethod -Uri "http://127.0.0.1:8000/customers/me/cart" -Headers $headers
```

Access tokens expire after 12 hours and are invalidated when the application restarts.

### Order lifecycle

Orders progress through `placed` → `confirmed` → `preparing` → `ready` →
`out_for_delivery` → `delivered`. Customers may cancel their own order while it is
`placed` or `confirmed`; terminal orders and invalid transitions are rejected.

### Staff roles and authorization

Configure the bootstrap administrator credentials in the environment before
starting the application. There are no default staff credentials:

```powershell
$env:ORDER_ADMIN_EMAIL = "admin@example.com"
$env:ORDER_ADMIN_PASSWORD = "replace-with-a-private-password"
```

Sign in at `/admin/login` to get an administrator bearer token. Administrators
can create, list, and deactivate restaurant manager accounts through `/admin/staff`.
Managers sign in at `/manager/login` with their provisioned email and password.
Managers can create/update restaurant and menu records, manage order statuses,
and view reports. Administrators can perform those same staff operations and
manage manager accounts. Customers cannot access staff-only operations, and
there is no public staff registration. Deactivating a manager immediately
invalidates their existing access tokens.

Use the returned manager or administrator bearer token for staff operations,
including `PATCH /orders/{order_id}/status` with a JSON body such as
`{"status":"confirmed"}`. Staff passwords are stored as salted PBKDF2 hashes.
Never commit real administrator credentials.

### Basic reports

Use the manager bearer token to request `GET /reports/summary`. The response
contains revenue by restaurant, menu-item quantities ranked from highest to
lowest, and order counts for each lifecycle status (including zero counts).
Revenue includes delivered orders only; cancelled and in-progress orders do not
contribute. Item popularity includes all non-cancelled orders. Tied item counts
are ordered by ascending menu-item ID, and restaurant revenue rows are ordered
by restaurant ID. With no orders, the report returns empty revenue/item lists
and zero counts for every status.

### Response and error conventions

- Successful creates use `201 Created`; successful customer deactivation uses `204 No Content`.
- `400`/`404` responses are used for missing or invalid resource relationships, `401` for missing or invalid authentication, `409` for workflow/state conflicts, `422` for Pydantic input validation, and `204` for no-content success.
- Error responses use FastAPI's JSON format: `{"detail": "message"}`.
- Checkout and cart reads use current menu prices and availability. Checkout stores an order snapshot and clears the cart only after successful persistence.

Representative data:
Restaurant records are stored in [`data/restaurants.json`](data/restaurants.json). Each record has an ID, name, cuisine, description, and rating.
Restaurant and menu-item create/update operations are persisted to the corresponding JSON files in `data/`.
Customer accounts, manager accounts, active carts, and order snapshots are stored in `data/customers.json`, `data/staff.json`, `data/carts.json`, and `data/orders.json`. Customer workflow endpoints other than registration and sign-in require `Authorization: Bearer <access_token>`. Passwords are stored as salted PBKDF2 hashes; bearer tokens expire after 12 hours and are invalidated when the application restarts.

JSON repository writes are staged in a temporary file in the same data directory
and then atomically replace the previous file. A failed write is returned as a
server error and leaves the previous file intact. Checkout persists the order
before clearing the cart; if order persistence fails, the request fails and the
cart remains available for retry. Malformed JSON or an unexpected document
shape is reported as a data error rather than treated as empty records.

Tests:
From the repository root, the command to run tests is:

python -m pytest

Repository structure
```text
app/
	api/routes/       (API route handlers)
	repositories/     (JSON data access)
	services/         (Restaurant operations)
	main.py           (FastAPI Entry)
	schemas.py       ( Pydantic)
data/
	restaurants.json  (Representative restaurant records)
tests/
scrum/
	team-agreement.md (Team agreement)
pyproject.toml      (Project requirements)
requirements.txt    (Pinned dependency list)
README.md
```
