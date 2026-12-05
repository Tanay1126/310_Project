# COSC 310 Milestone 3 Docker Release

This folder contains the Milestone 3 deployment bundle: backend and frontend
Dockerfiles, Docker Compose configuration, Nginx configuration, demo settings,
and demonstration JSON data. The build uses the repository root as its context
to access the application source and `requirements.txt`.

## Requirements

- Docker Desktop installed and running
- A clone of this repository

## Deploy

Run these commands from the repository root in PowerShell:

```powershell
Copy-Item docs/milestone3/.env.example docs/milestone3/.env
docker compose --env-file docs/milestone3/.env -f docs/milestone3/docker-compose.yml config
docker compose --env-file docs/milestone3/.env -f docs/milestone3/docker-compose.yml up --build -d
docker compose --env-file docs/milestone3/.env -f docs/milestone3/docker-compose.yml ps
```

The Compose file builds separate backend and frontend images. The frontend
waits for the backend health check before starting. The demo data in
`docs/milestone3/data` is bind-mounted into the backend container so changes
persist across container restarts.

## Access and demonstrate

- Frontend: <http://localhost:8080> (or the configured `FRONTEND_PORT`)
- Backend API: <http://localhost:8000>
- API documentation: <http://localhost:8000/docs>
- Frontend-proxied API documentation: <http://localhost:8080/docs>

The `.env.example` contains demo-only bootstrap administrator and customer
credentials. Copy it to `.env` as shown above; do not use these values for a
non-demo deployment or commit a real `.env` file.

Create the demo customer in the mounted data directory:

```powershell
docker compose --env-file docs/milestone3/.env -f docs/milestone3/docker-compose.yml run --rm backend python /app/docker/seed_demo_customer.py
```

Sign in to `/admin/login` with the administrator credentials in `.env`. Use the
returned bearer token in the API documentation to create a restaurant manager
with `POST /admin/staff`. Sign in to the frontend with the new manager account
to demonstrate restaurant/menu management, order status updates, and reports.
The demo customer credentials in `.env` can be used to demonstrate customer
registration/sign-in, carts, checkout, order history, and cancellation.

The JSON files in `data` provide the initial restaurant/menu catalogue and
empty customer, cart, order, and staff stores. The seed command adds the
configured demo customer idempotently.

Stop the containers without deleting the demonstration data:

```powershell
docker compose --env-file docs/milestone3/.env -f docs/milestone3/docker-compose.yml down
```
