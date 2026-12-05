# COSC 310 Milestone 3 Docker Release

This folder contains the Milestone 3 deployment bundle: backend and frontend
Dockerfiles, Docker Compose configuration, Nginx configuration, demo settings,
and demonstration JSON data. The Dockerfiles use the repository root as their
build context to access the application source and `requirements.txt`.

## Requirements

- Docker Desktop installed and running
- The submitted backend and frontend image tar files
- This repository checkout, including this folder and its demonstration data

## Build and export the release images

Run these commands from the repository root in PowerShell when preparing the
release. They create the exact image tags referenced by this folder's Compose
configuration:

```powershell
docker build -t cosc310-backend:local -f docs/milestone3/Dockerfile .
docker build -t cosc310-frontend:local -f docs/milestone3/FrontendDockerfile .
New-Item -ItemType Directory -Force release
docker save -o release/backend-m3.tar cosc310-backend:local
docker save -o release/frontend-m3.tar cosc310-frontend:local
```

Submit both tar files together with this repository folder. The deployment
Compose file references only the prebuilt image tags and does not build or pull
images.

## Deploy the submitted images

On the evaluation machine, after Docker Desktop is running and the image tar
files and repository checkout are available, run these commands from the
repository root in PowerShell:

```powershell
docker load -i release/backend-m3.tar
docker load -i release/frontend-m3.tar
docker compose -f docs/milestone3/docker-compose.yml config
docker compose -f docs/milestone3/docker-compose.yml up -d
docker compose -f docs/milestone3/docker-compose.yml ps
```

The frontend waits for the backend health check before starting. Demo data in
`docs/milestone3/data` is bind-mounted into the backend container so changes
persist across container restarts.

## Access and demonstrate

- Frontend: <http://localhost:8080>
- Backend API: <http://localhost:8000>
- API documentation: <http://localhost:8000/docs>
- Frontend-proxied API documentation: <http://localhost:8080/docs>

The Compose file uses the included `.env.example` directly for demo-only
bootstrap administrator and customer credentials, so no configuration edits
are required for evaluation. Do not use these values for a non-demo deployment.

Create the demo customer in the mounted data directory:

```powershell
docker compose -f docs/milestone3/docker-compose.yml run --rm backend python /app/docker/seed_demo_customer.py
```

Sign in to `/admin/login` with the administrator credentials listed in
`.env.example`. Use the returned bearer token in the API documentation to create
a restaurant manager with `POST /admin/staff`. Sign in to the frontend with the
new manager account to demonstrate restaurant/menu management, order status
updates, and reports. The demo customer credentials in `.env.example` can be
used to demonstrate customer registration/sign-in, carts, checkout, order
history, and cancellation.

The JSON files in `data` provide the initial restaurant/menu catalogue and
empty customer, cart, order, and staff stores. The seed command adds the
configured demo customer idempotently.

Stop the containers without deleting the demonstration data:

```powershell
docker compose -f docs/milestone3/docker-compose.yml down
```
