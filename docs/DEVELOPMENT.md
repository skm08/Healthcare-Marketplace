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

The seed creates 20 patients with complete contact/profile fields and initials avatars, 10 fictional doctors with profile details, chambers, weekly schedules and experience, and 10 fictional diagnostic centers with four tests each. It also creates doctor education posts, patient posts, comments/reactions, completed-visit doctor and center reviews, and sample appointments, a queue, messages and a diagnostic booking. Doctor/center verification is marked approved only so local discovery and booking journeys can be demonstrated; every profile and identifier is explicitly fictional.

The primary accounts are `patient@demo.example`, `doctor@demo.example`, and `center@demo.example`; additional accounts use `patient02`–`patient20`, `doctor02`–`doctor10`, and `center02`–`center10` at `demo.example`. Newly created accounts use `DemoOnly!Change2026`. They exist only after seeding and must never be used outside local development. The seed command refuses execution when `DEBUG=False` and is safe to rerun.

## Dependency changes

Update backend pinned dependencies deliberately and run compatibility/security checks. Commit the resolved `requirements.lock`. For frontend changes run npm inside the container, update `package-lock.json`, then rebuild. A persistent node_modules volume can outlive a dependency change; run `docker compose -f compose.dev.yaml exec frontend npm ci` after updating the lockfile.

## Development data reset

`docker compose -f compose.dev.yaml down` is the normal stop command. A complete local reset is destructive: first verify you are in this repository, confirm the project name is `healthcare_dev`, and back up anything needed. Only then run `docker compose -f compose.dev.yaml down --volumes` and start again. Never run this command with production configuration. A reset removes development database, media, static assets, and node_modules volumes.
