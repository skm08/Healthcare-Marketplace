# Shastho — Bangladesh Healthcare Marketplace

A Django 5.2 / Django REST Framework modular monolith with a React + TypeScript SPA and MySQL 8.4. Three marketplace roles connect patients, doctors, and diagnostic centers. Booking is free; advertisements are the intended revenue source. There are no payments, subscriptions, telemedicine, automated diagnoses, or prescription generation.

**Implementation and verification status:** See [the checklist](docs/IMPLEMENTATION_STATUS.md) and [open issues](docs/OPEN_ISSUES.md). This repository is an engineering implementation, not a legal, clinical, or independent security certification. Do not process real patient data until the launch controls in [SECURITY.md](docs/SECURITY.md) are satisfied.

For a feature inventory, repository map, development workflow, coding-agent guidance, and current limitations, start with [AGENTS.md](AGENTS.md) and the [project guide](docs/PROJECT_GUIDE.md).

## Start development

Install Docker Desktop with Linux containers and Docker Compose. No local MySQL installation is needed. From the repository root:

```sh
docker compose -f compose.dev.yaml up --build
```

Open <http://localhost:5173>. API and Django Admin use the same browser origin at `/api/v1/` and `/admin/`. Development migrations run at backend startup. Vite and Django reload source changes. Optionally copy `.env.example` to `.env` to override development defaults.

In another terminal:

```sh
docker compose -f compose.dev.yaml exec backend python manage.py seed_demo
docker compose -f compose.dev.yaml exec backend python manage.py createsuperuser
```

Demo records are fictional. The seed command is development-only; it must never be used for real professional verification. See [DEVELOPMENT.md](docs/DEVELOPMENT.md) for demo accounts, commands, and safe reset guidance.

## Verify

```sh
docker compose -f compose.dev.yaml exec backend python manage.py check
docker compose -f compose.dev.yaml exec backend ruff check .
docker compose -f compose.dev.yaml exec backend pytest
docker compose -f compose.dev.yaml exec frontend npm run typecheck
docker compose -f compose.dev.yaml exec frontend npm test -- --run
docker compose -f compose.dev.yaml exec frontend npm run build
```

MySQL test database creation requires a test-only database grant; see [TESTING.md](docs/TESTING.md). Results are recorded in [VERIFICATION.md](docs/VERIFICATION.md); the existence of a test or CI workflow does not mean it passed.

## Repository

```text
backend/             Django config, accounts, marketplace domain, migrations, tests
frontend/            React routes, components, API client, translations, tests
docker/              Backend/frontend images, Caddy, expiry process, backup scripts
compose.dev.yaml     MySQL, Django reload, Vite HMR, reservation expiry
compose.prod.yaml    MySQL, Gunicorn, Caddy/compiled SPA, reservation expiry
.github/workflows/   CI with isolated MySQL and build checks
docs/                Architecture, permissions, deployment, verification, limitations
```

Production is a separate deployment with HTTPS, secure cookies, a private database network, persistent volumes, non-root Django, and explicit migrations. Start with [DEPLOYMENT.md](docs/DEPLOYMENT.md), not the development configuration.

## Documentation

- [Architecture](docs/ARCHITECTURE.md), [database](docs/DATABASE.md), [API](docs/API.md), [permissions](docs/PERMISSIONS.md)
- [Development](docs/DEVELOPMENT.md), [Docker](docs/DOCKER.md), [testing](docs/TESTING.md)
- [Production deployment](docs/DEPLOYMENT.md), [backup/restore](docs/BACKUP_RESTORE.md), [security](docs/SECURITY.md)
- [Implementation status](docs/IMPLEMENTATION_STATUS.md), [verification evidence](docs/VERIFICATION.md), [open issues](docs/OPEN_ISSUES.md)
- [AI agent and developer project guide](docs/PROJECT_GUIDE.md), [repository agent instructions](AGENTS.md)
