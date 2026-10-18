# Verification evidence

Implementation session date: 2026-10-17 (Asia/Dhaka).

| Command/check | Actual result |
| --- | --- |
| `docker version` before startup | Docker CLI 29.6.1 present; Linux engine initially unavailable |
| Start installed Docker Desktop | Started hidden; subsequent engine check succeeded |
| `docker info --format '{{.ServerVersion}}'` | Passed; engine 29.6.1 |
| `docker compose -f compose.dev.yaml config --quiet` | Passed |
| `docker compose --env-file .env.production.example -f compose.prod.yaml config --quiet` | Passed; validates syntax/interpolation only, not usable production secrets |
| `docker compose -f compose.dev.yaml up -d db` | MySQL image pull in progress at initial entry |
| `docker compose --progress plain -f compose.dev.yaml build backend` | Build in progress at initial entry |

Further results must be appended after execution. No pending build, unexecuted test, or placeholder configuration is counted as a pass. Real-domain TLS, production SMTP, off-host backup restoration, encryption-at-rest, and independent legal/security review have not been performed in this development session.

## Continuation audit — 2026-10-18

| Exact command/check | Actual result |
| --- | --- |
| `git status --short --branch` | No commits on master; existing project source is untracked and preserved |
| `docker compose -f compose.dev.yaml ps` | MySQL 8.4 is running and healthy; full development stack not yet running at audit |
| `docker compose -f compose.dev.yaml config --quiet` | Passed |
| `docker compose -f compose.dev.yaml run --rm backend python manage.py check` | Passed, no issues |
| `docker compose -f compose.dev.yaml run --rm backend python manage.py migrate --noinput` | Passed, all accounts/domain/Django/Axes migrations applied on MySQL |
| `docker compose -f compose.dev.yaml run --rm backend python manage.py makemigrations --check --dry-run` | Passed, no changes detected |
| Initial `docker compose -f compose.dev.yaml run --rm backend pytest -q --cov=apps --cov-report=term-missing --cov-report=xml` | Interrupted after repeated setup errors; application user lacked test-database privileges. Not a passed run. Granted privileges on **development-only** `test_healthcare` and restarted with `-xq`. |

New authentication change awaiting regression results: password-reset token verification and password replacement now occur under a user row lock, preventing concurrent token reuse. Password-change validation also uses a fresh locked user. Auth request lengths are bounded, and password fields are marked sensitive for Django error reports. Real MySQL concurrency regressions added; SQLite skips are not counted as passes.

| Exact command/check | Actual result |
| --- | --- |
| `docker compose -f compose.dev.yaml run --rm backend pytest tests/test_auth.py -q` | Passed: 31 authentication tests on MySQL in 91.13 s. This includes role privilege escalation, CSRF/session login and logout, account suspension, profile edit, email verification/reset, file validation, and database-backed login lockout. One non-failing Django URLField transitional deprecation warning remains. |
| `backend/.venv/Scripts/python.exe -m pytest tests/test_auth.py::test_database_login_lockout -q` (development SQLite fallback) | Passed: 1 regression test after attaching the documented Django Axes DRF dispatcher. Real MySQL auth suite above also passes the same regression. |
| `docker compose -f compose.dev.yaml run --rm backend python manage.py spectacular --file /tmp/openapi.yaml --validate --fail-on-warn` | Passed: exit 0 with no schema warnings after typed serializer fields/dashboard schema were added by the API owner. |
| `docker compose -f compose.dev.yaml run --rm backend ruff check apps/accounts apps/core config tests apps/marketplace` (initial configuration) | Failed because Ruff traversed the host `.venv` bind mount (2,052 third-party lint findings). Added explicit venv exclusions; clean rerun pending. |

| `docker compose -f compose.dev.yaml run --rm backend ruff check apps/accounts apps/core config tests apps/marketplace` | Passed: all checks passed after Ruff venv exclusions and automatic import sorting. |
| `docker compose -f compose.dev.yaml run --rm backend ruff format --check apps/accounts apps/core config tests apps/marketplace` | Passed: 36 files already formatted. |
| `docker compose -f compose.dev.yaml up -d --build` | Passed: backend and expiry images built; Vite image built after `npm ci` reported 0 vulnerabilities; MySQL, Django, expiry scheduler, and frontend are running. All four containers report healthy/running and the compose command exited 0. |
| `Invoke-WebRequest http://localhost:5173/` | Passed: HTTP 200 from Vite homepage. |
| `Invoke-WebRequest http://localhost:5173/api/v1/health/` | Passed: HTTP 200 through Vite's same-origin API proxy. |
| `docker compose -f compose.dev.yaml exec -T backend env DJANGO_DEBUG=False DJANGO_SECRET_KEY='synthetic-deploy-check-key-0123456789-abcdef0123456789-abcdef' DJANGO_ALLOWED_HOSTS='example.test,localhost' DJANGO_CSRF_TRUSTED_ORIGINS='https://example.test' python manage.py check --deploy --fail-level WARNING` | Passed: system check identified no issues, using the running MySQL service and synthetic production-only settings. |
| `docker compose -f compose.dev.yaml exec -T frontend npm run typecheck` | Passed: `tsc -b` exit 0. |
| `docker compose -f compose.dev.yaml exec -T frontend npm run lint` | Passed: ESLint exit 0. |
| `docker compose -f compose.dev.yaml exec -T frontend npm test` first run | Failed: 27 passed, 2 profile-component tests errored because the tests rendered a protected account form without an authenticated user. Wrapped test rendering in `Protected`, matching the application route guard. |
| `docker compose -f compose.dev.yaml exec -T frontend npm test` after fix | Passed: 29 tests across 3 files. |
| `docker compose -f compose.dev.yaml exec -T frontend npm run build` | Passed: TypeScript check and Vite production build; 1,996 modules transformed, build finished in 17.16 s. |
| `docker compose -f compose.dev.yaml run --rm backend pytest apps/marketplace/tests/test_booking.py apps/marketplace/tests/test_queues.py -q` | Passed on MySQL: 25 booking/queue tests, 346.20 s. Includes slot reservation/cancellation, cross-chamber conflict, expiry, transition validation, diagnostic snapshots, service-state rules, queue serial, capacity, permissions and wait estimates. One non-failing Django URLField transitional deprecation warning. |
| `docker compose --env-file .env.production.example -f compose.prod.yaml config --quiet` | Passed: production Compose renders with example placeholders; values still require operator configuration. |
| `docker compose --env-file .env.production.example -f compose.prod.yaml build` | Passed: backend/Gunicorn, expiry scheduler, and Caddy/static frontend production images built; React production bundle compiled in the multi-stage build. |
| `docker run --rm healthcare_prod-proxy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile` | Failed as expected with unset `DOMAIN` and `ACME_EMAIL`; Caddy refused the empty email directive. |
| `docker run --rm -e DOMAIN=example.com -e ACME_EMAIL=operator@example.com healthcare_prod-proxy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile` | Passed: Caddyfile adapts and validates with required operator values. No certificate was requested. |
| `docker compose -f compose.dev.yaml run --rm backend pytest apps/marketplace/tests/test_provider_verification.py -q` | Passed on MySQL: 3 tests verify identity edits reset approval, clients cannot assign verification, and admin updates preserve concurrent profile fields. |
| `docker compose -f compose.dev.yaml run --rm backend pytest apps/marketplace/tests/test_booking_concurrency.py -q` | Passed on MySQL: two patients race for one provider slot; exactly one appointment/reservation persisted (1 test, 39.53 s). |
| `docker compose -f compose.dev.yaml run --rm backend pytest apps/marketplace/tests/test_booking.py -k 'direct_appointment or direct_diagnostic or future_diagnostic' -q` | Passed on MySQL: 3 focused tests verify that direct appointment/diagnostic completion closes existing queue entries and future diagnostic bookings cannot be marked no-show (22 other tests deselected). |
| `docker compose -f compose.dev.yaml run --rm backend ruff check apps/accounts apps/core config tests apps/marketplace` after transition changes | Passed: all checks passed. |
| `docker compose -f compose.dev.yaml run --rm backend ruff format --check apps/accounts apps/core config tests apps/marketplace` after transition changes | Passed: 38 files already formatted. |
| `docker compose -f compose.dev.yaml run --rm backend python manage.py check` after transition changes | Passed: no issues. |
| `docker compose -f compose.dev.yaml run --rm backend ruff check apps/marketplace/admin.py apps/marketplace/views.py apps/marketplace/tests/test_provider_verification.py` | Passed: all checks passed after provider locking changes. |
| `docker compose -f compose.dev.yaml run --rm backend ruff format --check apps/marketplace/admin.py apps/marketplace/views.py apps/marketplace/tests/test_provider_verification.py` | Passed: 3 files already formatted. |
| `docker compose -f compose.dev.yaml run --rm --no-deps frontend sh -c 'apk add --no-cache chromium >/tmp/chromium-install.log && PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium-browser PLAYWRIGHT_BASE_URL=http://frontend:5173 npm run test:e2e'` | Not completed: Alpine package installation remained active without output and was stopped; browser tests were not run. Frontend unit tests/build are separate passing checks above. |
| `docker compose -f compose.dev.yaml run --rm backend python manage.py migrate --noinput` | Passed on MySQL: added conversation message-ID read cursors using `marketplace.0002_conversation_first_read_message_id_and_more`. |
| `docker compose -f compose.dev.yaml run --rm backend pytest -q --cov=apps --cov-report=term --cov-report=xml` | Passed: 82 backend tests against MySQL in 486.51 s; overall coverage 88% (1,836 statements, 223 missed). One non-failing Django URLField transitional deprecation warning. |
| Focused `test_messaging.py`, `test_medical_records.py`, `test_marketplace_api.py`, `test_content_api.py`, and queue regression runs | Passed on MySQL: message read cursors/membership/images, atomic clinical record create/correction, appointment and diagnostic API workflows, credential private downloads, ownership, content moderation and sponsored ad filtering. Each suite's exact invocation is retained in the test source; full suite result above covers the complete current set. |
| `docker compose -f compose.dev.yaml run --rm backend python manage.py check` after final backend updates | Passed: no issues. |
| `docker compose -f compose.dev.yaml run --rm backend python manage.py makemigrations --check --dry-run` after final backend updates | Passed: no changes detected. |
| `docker compose -f compose.dev.yaml run --rm backend python manage.py spectacular --file /tmp/openapi.yaml --validate --fail-on-warn` after messaging contract updates | Passed: no schema warnings. |
| `docker compose -f compose.dev.yaml run --rm backend ruff check apps/accounts apps/core config tests apps/marketplace` / `ruff format --check ...` | Passed: all checks passed; 42 files formatted. |
| `docker compose -f compose.dev.yaml exec -T frontend npm run lint` / `npm test` | Passed: ESLint clean; 29 tests across 3 files. |
| `docker compose -f compose.dev.yaml exec -T frontend npm run typecheck` / `npm run build` | Passed: TypeScript check and Vite production build (1,996 modules). |
| `docker compose --env-file .env.production.example -f compose.prod.yaml config --quiet` / `... build` | Passed again after latest backend/frontend changes: production configuration valid and backend, expiry, and proxy images built. |
| `docker compose -f compose.dev.yaml up -d --force-recreate backend` after allowlist changes; `docker compose -f compose.dev.yaml up -d --wait --wait-timeout 90` | Passed: added the internal `frontend` hostname to the development host and CSRF allowlists; all development services report healthy. |
| `docker run --rm --ipc=host --network healthcare_dev_default --mount "type=bind,source=F:\Business Project\Healthcare Marketplace\frontend,target=/app" --mount type=volume,source=healthcare_dev_development_node_modules,target=/app/node_modules --workdir /app -e PLAYWRIGHT_BASE_URL=http://frontend:5173 mcr.microsoft.com/playwright:v1.64.1-noble npm run test:e2e` first run | Failed: Vite rejected the internal `frontend` host, causing registration requests to fail. Added only `frontend` to Vite `server.allowedHosts`; the second run exposed Django's corresponding development host/CSRF allowlist omission. |
| Same Playwright command after the Vite, `ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS` development updates | Passed: 2 browser tests (patient registration/login/profile/password/logout and Bangla login/password recovery) in 42.1 s. This does not test every acceptance scenario A–F. |

## Final continuation verification — 2026-10-18

| Exact command/check | Actual result |
| --- | --- |
| `docker compose -f compose.dev.yaml exec -T frontend npm run lint` | Passed after adding the date-aware visit-action guard. |
| `docker compose -f compose.dev.yaml exec -T frontend npm run typecheck` | Passed after the visit UI change. |
| `docker compose -f compose.dev.yaml exec -T frontend npm test` | Passed: 29 tests across 3 files. |
| `docker compose -f compose.dev.yaml exec -T frontend npm run build` | Passed: 1,996 modules transformed and Vite production bundle generated. |
| `docker run --rm --ipc=host --network healthcare_dev_default --mount "type=bind,source=F:\Business Project\Healthcare Marketplace\frontend,target=/app" --mount type=volume,source=healthcare_dev_development_node_modules,target=/app/node_modules --workdir /app -e PLAYWRIGHT_BASE_URL=http://frontend:5173 mcr.microsoft.com/playwright:v1.64.1-noble npm run test:e2e` | Passed: all 4 browser tests in 1.7 minutes. Covers auth/profile/password, Bangla auth, patient appointment request and doctor confirmation, diagnostic booking and center confirmation, and hiding future-date check-in actions. Does not cover full service completion, medical-record/review completion, messaging, or scenarios C–F. Development-only rate-limit counters were reset after earlier repeated local reruns. |
| Same Playwright command after adding the patient-doctor messaging journey | Passed: all 5 tests together in 2.0 minutes. Adds conversation initiation, patient message, provider reply, and unread-state checks. Run after restarting the development backend and resetting development-only auth throttle counters, since prior retries had consumed local throttles. |
| `docker compose --env-file .env.production.example -f compose.prod.yaml build` | Passed after final UI updates: backend, expiry, and Caddy/static frontend images built; embedded React production bundle compiled. |

## Diagnostic-center review feature — 2026-10-19

| Exact command/check | Actual result |
| --- | --- |
| `docker compose -f compose.dev.yaml exec -T backend python manage.py makemigrations marketplace` | Passed: created `marketplace.0003_diagnosticreview` for a review tied one-to-one to a diagnostic booking. |
| `docker compose -f compose.dev.yaml exec -T backend python manage.py migrate --noinput` | Passed against the development MySQL database; `marketplace.0003_diagnosticreview` applied. |
| `docker compose -f compose.dev.yaml exec -T backend pytest apps/marketplace/tests/test_diagnostic_reviews.py -q` | Passed against MySQL: 3 tests in 86.94 s. Covers patient eligibility, non-patient denial, duplicate prevention, public moderation visibility, private pending review access, and center rating summaries. One existing Django URLField transitional deprecation warning. |
| `docker compose -f compose.dev.yaml exec -T backend python manage.py seed_demo` | Passed: development dataset populated with 20 patients, 10 doctors, 10 centers, test listings, and completed doctor/center review data. |
| Seed-count query over `DiagnosticReview` and related booking/provider data | Passed: 20 demo diagnostic reviews, all published and linked to completed center bookings. |
| `docker compose -f compose.dev.yaml exec -T backend python manage.py check` | Passed: no issues. |
| `docker compose -f compose.dev.yaml exec -T backend python manage.py spectacular --file /tmp/openapi.yaml --validate --fail-on-warn` | Passed after adding explicit schema types/read-only status handling; no warnings or errors. |
| `docker compose -f compose.dev.yaml exec -T backend python manage.py makemigrations --check --dry-run` | Passed: no model changes missing from migrations. |
| `docker compose -f compose.dev.yaml exec -T backend ruff check apps/marketplace` and `ruff format --check apps/marketplace` | Passed: all checks passed; 24 files formatted. |
| `docker compose -f compose.dev.yaml exec -T frontend npm run typecheck`, `npm run lint`, `npm test -- --run` | Passed: TypeScript and ESLint checks clean; 29 tests across 3 files. |
| `docker compose -f compose.dev.yaml exec -T frontend npm run build` | Passed: TypeScript and optimized Vite production build completed (1,996 modules). |
| Full backend suite/coverage after this feature | Not run in this feature session. The previous 82-test/88% measurement predates this feature and must not be presented as current coverage. |
