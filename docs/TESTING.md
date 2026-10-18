# Testing

## Backend on MySQL

Start development services, then grant only the development account access to its disposable test database. This privilege must never be granted to the production application user:

```sh
docker compose -f compose.dev.yaml exec db sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot -e "GRANT ALL PRIVILEGES ON test_healthcare.* TO '\''healthcare'\''@'\''%'\'';"'
docker compose -f compose.dev.yaml exec backend ruff check .
docker compose -f compose.dev.yaml exec backend python manage.py check
docker compose -f compose.dev.yaml exec backend python manage.py makemigrations --check --dry-run
docker compose -f compose.dev.yaml exec backend pytest --cov=apps --cov-report=term-missing --cov-report=xml --cov-fail-under=85
```

The shell quoting above is for bash; PowerShell users can enter `docker compose -f compose.dev.yaml exec db mysql -uroot -p` and execute `GRANT ALL PRIVILEGES ON test_healthcare.* TO 'healthcare'@'%';` interactively with the development root password. Adapt the test database/user if environment names changed. pytest creates/drops only its test database; do not point tests at production.

Critical checks cover role and object authorization, appointment/diagnostic transitions, expiration, reservation overlap, queue serial/state integrity, stale estimates, conversation membership, clinical authorship/revisions, file validation, review eligibility, and public-content moderation. Transaction concurrency tests require independent database connections and MySQL; skipped SQLite tests do not count as passed MySQL coverage.

## Frontend

```sh
docker compose -f compose.dev.yaml exec frontend npm run typecheck
docker compose -f compose.dev.yaml exec frontend npm run lint
docker compose -f compose.dev.yaml exec frontend npm test -- --run
docker compose -f compose.dev.yaml exec frontend npm run build
```

Browser tests must use synthetic fixtures with the backend running and check actual mutations, ownership denials, login/session behavior, booking, queue transitions, private records, messaging, and responsive navigation. See frontend package scripts for the implemented Playwright command. Installing browsers may require network access and Linux system dependencies. Do not call a browser test passed when only TypeScript compiled.

## Production configuration

Use isolated test secrets and a reserved test hostname:

```sh
docker compose --env-file .env.production -f compose.prod.yaml run --rm backend python manage.py check --deploy --fail-level WARNING
docker compose --env-file .env.production -f compose.prod.yaml config --quiet
docker compose --env-file .env.production -f compose.prod.yaml build
```

Real TLS, DNS, SMTP delivery, scanning, encryption-at-rest, off-host backups, restoration objectives, and external monitoring require deployment-specific verification. CI cannot establish legal or clinical suitability.

CI runs a real MySQL 8.4 service, migration drift checks, lint, Python tests, coverage, OpenAPI validation, frontend checks/build, and Docker builds/startup. The 85% backend gate is deliberate; failures must be addressed by meaningful tests or implementation, not by silently reducing the threshold. Exact executed results belong in VERIFICATION.md.
