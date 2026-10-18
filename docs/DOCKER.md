# Docker operations

| Configuration | Backend | Frontend | Database | Transport |
| --- | --- | --- | --- | --- |
| Development | Django runserver with source bind mount | Vite HMR | MySQL 8.4, named volume | localhost:5173 HTTP |
| Production | Gunicorn, UID 10001 | Compiled SPA served by Caddy | MySQL 8.4, internal network | Operator domain HTTPS |

The Python image compiles dependencies in a builder stage and copies the virtual environment into a smaller runtime. It includes the MySQL native client runtime. The frontend uses `npm ci`, builds in a separate stage, and copies only the output to Caddy. No frontend development server runs in production.

```sh
docker compose -f compose.dev.yaml config --quiet
docker compose -f compose.dev.yaml build
docker compose -f compose.dev.yaml up -d --wait
docker compose -f compose.dev.yaml ps
docker compose -f compose.dev.yaml logs --tail=100
docker compose --env-file .env.production -f compose.prod.yaml config --quiet
docker compose --env-file .env.production -f compose.prod.yaml build
```

Never print production `docker compose config` output in shared logs; it contains interpolated environment secrets. Use `--quiet` for validation. `.dockerignore` prevents `.env`, local uploads, databases, and secret directories from entering the build context.

Production containers have restart policies and resource limits; the application has a read-only root filesystem, temporary `/tmp`, no Linux capabilities, and no privilege escalation. Django has dedicated writable public/private/static volumes. Caddy requires network access for certificates; the database network is internal and has no published port. Caddy alone publishes 80/443. Public images are served separately from private documents.

Health checks confirm the MySQL application login and Django health endpoint. Startup ordering is a readiness aid, not automatic recovery from every runtime failure. Configure external availability checks and alerts for database health, application latency, disk space, certificate renewal, and expiry failures. Resource limits are initial operational defaults, not capacity measurements.

Database initialization happens only when its volume is empty. Editing an environment password does not rotate an existing MySQL account. Rotate users/credentials explicitly and update application secrets together.

Base image tags currently track supported patch releases. For an approved production release, record immutable image digests, scan built images, and keep the previous known-good release available. Run migrations explicitly before starting a new release; application processes never race to migrate in production.
