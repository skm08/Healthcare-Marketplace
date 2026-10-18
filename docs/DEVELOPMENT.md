# Development

## Prerequisites

Docker Engine/Desktop in Linux-container mode, Docker Compose v2, and Git. Windows users should enable WSL2 support. Allocate sufficient memory for MySQL and image builds (4 GB is a practical minimum). Do not install MySQL on the host for the documented path.

```sh
docker compose -f compose.dev.yaml up --build
```

The site is at <http://localhost:5173>. API root: <http://localhost:5173/api/v1/>. Admin: <http://localhost:5173/admin/>. No MySQL port is exposed. Django automatically reloads Python; Vite provides HMR. Database and uploaded files persist across container recreation.

`.env` is optional because local-only defaults are in Compose. Copy `.env.example` when changing ports or configuration. Changing `FRONTEND_PORT` also requires updating `DJANGO_CSRF_TRUSTED_ORIGINS`. Never reuse local demo credentials or secrets in production.

## Commands

```sh
# Stop without removing database/media volumes
docker compose -f compose.dev.yaml down
# Rebuild images and start in background
docker compose -f compose.dev.yaml up -d --build
# Follow service logs
docker compose -f compose.dev.yaml logs -f backend frontend expiry
# Apply migrations explicitly
docker compose -f compose.dev.yaml exec backend python manage.py migrate
# Generate migrations after intentional model changes
docker compose -f compose.dev.yaml exec backend python manage.py makemigrations
# Create an internal administrator
docker compose -f compose.dev.yaml exec backend python manage.py createsuperuser
# Fictional demonstration data
docker compose -f compose.dev.yaml exec backend python manage.py seed_demo
# Backend tests (test database permission prerequisite: TESTING.md)
docker compose -f compose.dev.yaml exec backend pytest
# Frontend checks
docker compose -f compose.dev.yaml exec frontend npm run typecheck
docker compose -f compose.dev.yaml exec frontend npm run lint
docker compose -f compose.dev.yaml exec frontend npm test -- --run
```

Demo accounts are `patient@demo.example`, `doctor@demo.example`, and `center@demo.example`, each using `DemoOnly!Change2026`. They exist only after seeding and must never be used outside local development. The seed command refuses execution when `DEBUG=False`. Seed profiles explicitly use fictional registration identifiers. Re-running reuses named demo accounts.

## Dependency changes

Update backend pinned dependencies deliberately and run compatibility/security checks. Commit the resolved `requirements.lock`. For frontend changes run npm inside the container, update `package-lock.json`, then rebuild. A persistent node_modules volume can outlive a dependency change; run `docker compose -f compose.dev.yaml exec frontend npm ci` after updating the lockfile.

## Development data reset

`docker compose -f compose.dev.yaml down` is the normal stop command. A complete local reset is destructive: first verify you are in this repository, confirm the project name is `healthcare_dev`, and back up anything needed. Only then run `docker compose -f compose.dev.yaml down --volumes` and start again. Never run this command with production configuration. A reset removes development database, media, static assets, and node_modules volumes.
