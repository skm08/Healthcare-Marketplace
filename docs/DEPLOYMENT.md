# Production deployment

This is a production-oriented single-server configuration. Passing build checks does not authorize serving real patients. Complete the operational and legal checks in SECURITY.md and resolve OPEN_ISSUES.md first.

## Operator prerequisites

A hardened Linux Docker host; a real DNS domain pointing to it; inbound TCP 80/443 and UDP 443 where desired; outbound access for ACME and configured SMTP; encrypted host volumes; monitored off-host backups; independent security review; and accountable staff for provider verification, moderation, incidents, and clinical correction requests.

Copy `.env.production.example` to `.env.production`, restrict it to the deployment operator, and replace every placeholder. Required: `DOMAIN`, `ACME_EMAIL`, `DJANGO_SECRET_KEY` (at least 50 cryptographically random characters), separate `MYSQL_PASSWORD` and `MYSQL_ROOT_PASSWORD`, `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL`. Database name/user and SMTP port are configurable. Do not commit this file.

The entrypoint rejects missing, development, and placeholder production secrets. Compose refuses empty required variables. Domain validity, DNS ownership, SMTP credentials, and certificate issuance require actual operator configuration and cannot be proven from example files.

## Deploy

```sh
docker compose --env-file .env.production -f compose.prod.yaml config --quiet
docker compose --env-file .env.production -f compose.prod.yaml build
docker compose --env-file .env.production -f compose.prod.yaml up -d db --wait
# Run once per release; never automatically from every application replica.
docker compose --env-file .env.production -f compose.prod.yaml run --rm backend python manage.py migrate --noinput
docker compose --env-file .env.production -f compose.prod.yaml run --rm backend python manage.py collectstatic --noinput
docker compose --env-file .env.production -f compose.prod.yaml run --rm backend python manage.py check --deploy --fail-level WARNING
docker compose --env-file .env.production -f compose.prod.yaml run --rm backend python manage.py createsuperuser
docker compose --env-file .env.production -f compose.prod.yaml run --rm backend python manage.py setup_admin_groups
docker compose --env-file .env.production -f compose.prod.yaml up -d --wait
```

Visit `https://YOUR_DOMAIN/`, `/api/v1/health/`, and `/admin/`. Verify cookie flags, login/logout/CSRF, profile permissions, uploads, queue freshness, password reset delivery, and expiring reservations. Use synthetic accounts until all checks pass. Never seed production demo data.

Caddy obtains and renews TLS automatically when DNS and ports are correct. Persist `caddy_data`; private keys are not committed. Keep Django reachable only over the private Docker network because Django trusts the proxy's forwarded protocol header. Deploy the proxy and Django as one controlled trust boundary. Do not publish backend or MySQL ports.

The Unfold theme assets are collected with the rest of Django static files and served by Caddy under `/static/`; `/admin/` is reverse-proxied to Gunicorn. After deployment, sign in over HTTPS and confirm theme CSS/JS, CSRF-protected form submission, session cookie flags, and authorized credential downloads. Keep admin access behind the configured network gateway/MFA controls; do not expose broad staff groups by default. See [ADMIN_PANEL.md](ADMIN_PANEL.md).

## Secrets

Environment injection is supported by Compose; avoid values in shell history and CI output. The backend entrypoint also supports `DJANGO_SECRET_KEY_FILE`, `MYSQL_PASSWORD_FILE`, and `EMAIL_HOST_PASSWORD_FILE` when mounted through a local Compose override or orchestration secret manager. The MySQL image supports its corresponding `_FILE` variables; update both services together in such an override. Do not expose application secrets to the frontend build. Rotate Django signing keys with a planned session/token invalidation policy and rotate database/SMTP passwords independently.

## Releases and recovery

Take an encrypted backup and verify its availability before schema changes. Use a maintenance window for incompatible migrations. Rollback is straightforward only for code compatible with the migrated schema; otherwise use a tested restoration plan and explicitly accept its data loss window. Keep deployment logs free of healthcare content and query strings containing recovery tokens.

Backups, restores, monitoring, disk encryption, malware scanning/quarantine, administrator MFA or an upstream administrative access gateway, SMTP delivery, retention policy approval, and incident response are operator responsibilities. Their actual configuration must be checked before launch; they are not made complete merely by deploying these containers.
