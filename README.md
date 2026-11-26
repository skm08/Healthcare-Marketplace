# Shastho — Bangladesh Healthcare Marketplace

A Django 5.2 / Django REST Framework modular monolith with a React + TypeScript SPA and MySQL 8.4. Three marketplace roles connect patients, doctors, and diagnostic centers. Booking is free; advertisements are the intended revenue source. There are no payments, subscriptions, telemedicine, automated diagnoses, or prescription generation.

**Implementation and verification status:** See [the checklist](docs/IMPLEMENTATION_STATUS.md) and [open issues](docs/OPEN_ISSUES.md). This repository is an engineering implementation, not a legal, clinical, or independent security certification. Do not process real patient data until the launch controls in [SECURITY.md](docs/SECURITY.md) are satisfied.

For a feature inventory, repository map, development workflow, coding-agent guidance, and current limitations, start with [AGENTS.md](AGENTS.md) and the [project guide](docs/PROJECT_GUIDE.md).

## Run locally

### Docker Compose (recommended)

Install Docker Desktop/Engine with Linux containers and Compose v2. No host Python, Node, or MySQL installation is needed. From the repository root, start MySQL, Django, Vite, and the reservation-expiry service:

```sh
docker compose -f compose.dev.yaml up --build
```

The backend applies migrations at startup. Open <http://localhost:5173>; Vite proxies the API, Django Admin, and media requests through the same origin. The backend is not published directly to the host, and MySQL has no published host port.

Useful local addresses:

- Website: <http://localhost:5173>
- API: <http://localhost:5173/api/v1/>
- Django Admin: <http://localhost:5173/admin/>
- Django health check: <http://localhost:5173/api/v1/health/>

Optional: copy `.env.example` to `.env` in the repository root to override Compose's local defaults. These values are for development only.

In a second terminal, run optional demo/admin setup:

```sh
docker compose -f compose.dev.yaml exec backend python manage.py seed_demo
docker compose -f compose.dev.yaml exec backend python manage.py createsuperuser
docker compose -f compose.dev.yaml exec backend python manage.py setup_admin_groups
```

Demo data is fictional and development-only; never use it for real professional verification or production. The seed command is safe to rerun. See [DEVELOPMENT.md](docs/DEVELOPMENT.md) for demo accounts and additional commands.

To stop the stack while preserving the database and uploaded media volumes, run `docker compose -f compose.dev.yaml down`. For logs, use `docker compose -f compose.dev.yaml logs -f backend frontend expiry`. A volume reset deletes local database/media data; see the safe reset instructions in [DEVELOPMENT.md](docs/DEVELOPMENT.md).

The Django Admin uses Django Unfold. Create a superuser first; run `setup_admin_groups` before assigning staff to the least-privilege groups. See [ADMIN_PANEL.md](docs/ADMIN_PANEL.md) for role boundaries and workflows.

### Without Docker (host processes)

This runs Django and Vite on your computer but still requires a local **MySQL 8.4** server. SQLite is not the supported development database. Install Python 3.12, Node.js 22 with npm, MySQL 8.4, and the native build prerequisites for `mysqlclient`. On Debian/Ubuntu/WSL2, the MySQL client build prerequisites are:

```sh
sudo apt-get update
sudo apt-get install -y build-essential pkg-config default-libmysqlclient-dev
```

Create a local database and account using a MySQL administrator. Use a local-only password and make `MYSQL_PASSWORD` below match it:

```sql
CREATE DATABASE healthcare CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER 'healthcare'@'localhost' IDENTIFIED BY 'change-this-local-password';
GRANT ALL PRIVILEGES ON healthcare.* TO 'healthcare'@'localhost';
```

In PowerShell, from the repository root, set the Django/database variables and install the locked backend requirements:

```powershell
$env:DJANGO_DEBUG = "True"
$env:DJANGO_SECRET_KEY = "local-development-only-change-me-not-a-production-secret"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1"
$env:DJANGO_CSRF_TRUSTED_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
$env:DATABASE_ENGINE = "mysql"
$env:MYSQL_DATABASE = "healthcare"
$env:MYSQL_USER = "healthcare"
$env:MYSQL_PASSWORD = "change-this-local-password"
$env:MYSQL_HOST = "localhost"
$env:MYSQL_PORT = "3306"
$env:EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --require-hashes -r requirements.lock
python manage.py migrate
# Optional: create fictional demo data and an admin account.
python manage.py seed_demo
python manage.py createsuperuser
python manage.py setup_admin_groups
python manage.py runserver 127.0.0.1:8000
```

If PowerShell does not allow virtual-environment activation, call `backend\.venv\Scripts\python.exe` directly from the repository root. A native Windows install of `mysqlclient` may require additional compiler/connector setup; Docker or WSL2 avoids most host-specific build issues. The `.env` file is read by Docker Compose, but Django does not load it automatically when run directly; set the variables in the backend terminal as shown.

In a second PowerShell terminal, start the frontend:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. Vite's configured proxy sends `/api/`, `/admin/`, `/media/`, and `/static/` requests to Django at `http://localhost:8000`.

Compose also runs the reservation-expiry loop every minute. For host-based booking tests, open a third PowerShell terminal, reapply the backend environment variables above, activate `backend\.venv`, and run this loop; without it, expired temporary reservations will not be released automatically:

```powershell
Set-Location backend
.\.venv\Scripts\Activate.ps1
while ($true) {
    python manage.py expire_reservations
    Start-Sleep -Seconds 60
}
```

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

- [Architecture](docs/ARCHITECTURE.md), [database](docs/DATABASE.md), [API](docs/API.md), [permissions](docs/PERMISSIONS.md), [admin panel](docs/ADMIN_PANEL.md)
- [Development](docs/DEVELOPMENT.md), [Docker](docs/DOCKER.md), [testing](docs/TESTING.md)
- [Production deployment](docs/DEPLOYMENT.md), [backup/restore](docs/BACKUP_RESTORE.md), [security](docs/SECURITY.md)
- [Implementation status](docs/IMPLEMENTATION_STATUS.md), [verification evidence](docs/VERIFICATION.md), [open issues](docs/OPEN_ISSUES.md)
- [AI agent and developer project guide](docs/PROJECT_GUIDE.md), [repository agent instructions](AGENTS.md)
- [Frontend design tokens and shared patterns](docs/FRONTEND_DESIGN_SYSTEM.md), [redesign routes and remaining UI scope](docs/FRONTEND_REDESIGN.md)
