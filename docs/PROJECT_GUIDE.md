# Project guide for developers and AI agents

This guide records the features and development practices present in the repository. It complements, rather than replaces, the focused architecture, API, database, permission, testing, security, deployment, and verification documents linked below. Source code and executed tests are authoritative when this guide and the implementation differ. Do not treat a feature as production-ready merely because its source exists.

## Product and boundaries

Shastho is a Bangladesh-focused healthcare marketplace for exactly three public account roles: patients, doctors, and diagnostic centers. The application supports discovery and coordination for in-person care. Accounts and bookings are free; advertising is the intended revenue model. It does not process payments or charge booking fees.

Do not add payment processing, subscriptions, telemedicine/video, home visits, pharmacy ordering, insurance, hospital management, AI diagnosis/advice, automated prescriptions, audio/video posts, report-file delivery, or native mobile apps as part of ordinary implementation work. Keep legal, clinical, privacy, and regulatory claims modest: this repository is an engineering implementation, not approval to serve real patients.

## Current architecture

- **Backend:** Django 5.2, Django REST Framework, Django Admin, and Django ORM. This is a modular monolith, not a collection of services.
- **Database:** MySQL 8.4 with InnoDB, utf8mb4, constraints, transactions, and row locks for critical state changes. SQLite is not accepted as evidence for MySQL concurrency behavior.
- **Frontend:** React, TypeScript, Vite, React Router, TanStack Query, and Tailwind/CSS components. The SPA and API share an origin in production; Vite proxies the API in development.
- **Authentication:** Django sessions and CSRF, with HttpOnly cookies. Do not introduce JWT or browser-local secret storage without a demonstrated requirement.
- **Infrastructure:** Compose development and production stacks, Gunicorn, a Caddy reverse proxy, persistent storage, an expiry process, and GitHub Actions CI.
- **Time and money:** Store timezone-aware UTC timestamps, display Bangladesh time (`Asia/Dhaka`), and use decimal BDT values.

Detailed diagrams and request boundaries: [ARCHITECTURE.md](ARCHITECTURE.md). Database relationships and constraints: [DATABASE.md](DATABASE.md).

## Feature inventory

### Accounts, profiles, and access

- Registration, login, logout, password reset/change, email verification, session restoration, CSRF protection, and login throttling.
- Custom user model with patient, doctor, and center roles; profile fields include name, contact details, district/address, date of birth, gender, and image.
- Patients edit their own profile. Doctors and centers manage their public provider profile. Public registration cannot set staff, superuser, or verification privileges.
- Doctors and centers submit private credential images for manual administrative verification. Verification is separate from email/phone verification. Approved, pending, rejected, and suspended states are represented.
- Providers can maintain experience and, for doctors, chambers, recurring availability, and date exceptions.
- Django Admin provides controlled provider verification, content/review moderation, and ad management. Clinical record contents and private message bodies are not registered for ordinary admin browsing.

### Public discovery and provider profiles

- Search/filter approved doctor and diagnostic-center profiles and their publicly available information.
- Doctor detail pages show professional claims, manual-verification context, experience, chambers, fees, schedules, published content, reviews, and booking controls.
- Center detail pages show published tests, prices, preparation and turnaround estimates, rating summaries, and approved reviews.
- Unverified or suspended providers are not publicly bookable. Public profile and post images are intentionally public after upload; profile-image moderation is a known gap.

### Doctor appointments and queues

- Generate appointment slots from chamber schedules and exceptions. A patient requests a slot; the doctor confirms/rejects; eligible cancellation, check-in, completion, and no-show transitions are enforced by backend services.
- Temporary reservations expire through a scheduled management process. MySQL transactions/locks and reservation constraints protect a doctor from duplicate or cross-chamber overlap bookings. Historical appointments remain after cancellation.
- Per-session queues support serials, check-in, walk-ins, waiting/service/completion/skip/no-show states, pause/resume, and estimates with stale-data handling. Patients see their own queue position and never see other patients' names.
- Queue estimates are approximate, explicitly labeled, and distinct from diagnostic report turnaround estimates.

### Diagnostic services, bookings, queues, and reviews

- Centers publish and update test catalog entries with category, description, BDT price, preparation, turnaround estimate, availability, and sample requirement.
- Patients request one-test bookings. Booking-time price/turnaround values are snapshots; centers manage the booking lifecycle and queue check-in.
- Date/category queues use serials and estimated waits. Test completion counts come from platform bookings, not unverified center claims.
- A patient may review a diagnostic center only after a diagnostic booking they own is marked completed. The database enforces one review per booking. New reviews are pending moderation; patients may see their own pending review, while the public sees only approved reviews for active, approved centers. Provider profiles aggregate published center ratings.
- API: `GET/POST /api/v1/diagnostic-reviews/`; filter public reviews with `?center=PROVIDER_ID`; a patient can query their own booking review with `?booking=BOOKING_ID`. The POST body is `{booking, rating, text}`. The read-only `status` is controlled by moderation.

### Private messages

- One-to-one text and validated image messages between patient–doctor, patient–center, and doctor–center pairs. No patient-to-patient or group chats.
- Every read/write validates conversation membership. Inbox unread counts, monotonic message read cursors, pagination/incremental fetch, polling, and abuse reports are supported.
- Message images use authorized retrieval; arbitrary file attachments and automatic clinical-record sharing are not supported. Messaging is not emergency care or telemedicine.

### Clinical records

- A verified doctor can author a record only for their eligible completed appointment. Patients read their own records; doctors read records they authored for authorized visits; centers cannot access them.
- Corrections preserve prior versions and require a reason. Sensitive reads/changes are audited without storing clinical contents in the audit event. Records are not casually hard-deleted.
- Retention and account-deletion operations need further policy/legal design; configured retention periods do not equal a complete deletion workflow.

### Posts, comments, reactions, follows, and doctor reviews

- Patients and doctors can create text/image posts; posts are moderated before public publication. Owners can manage their own posts and report content.
- Doctor posts support authenticated reactions and comments. Users can follow doctors within the defined role policy. Verified-author indicators derive from provider status, not client input.
- Doctor reviews are linked one-to-one to a completed consultation and become public only after approval. They describe patient experience, not clinical superiority.

### Advertisements and dashboards

- Admin-managed advertisements have image, destination, placement, active dates, and sponsored labeling. Only active ads for the requested placement are returned. Ads are not targeted from health records, messages, diagnoses, prescriptions, or bookings.
- Patient, doctor, and center dashboards derive counts from stored appointments/bookings, queues, posts, ratings, and unread messages. Do not accept submitted counts or fees from the client.

### Frontend and language support

- Public pages include home, provider directories/details, content feed, authentication, and informational/privacy/terms pages. Authenticated areas cover patient dashboards/profiles/visits/queues/records/messages/content and provider management.
- Shared loading, error, empty, form, badge, and pagination components are in `frontend/src/components/`.
- A 2026-10-21 design pass adds responsive public/workspace shells, verified provider cards, URL-backed provider filters, a real diagnostic test catalog, shared teal/slate tokens, and core Bangla/English strings. It is partial route-by-route UX work; see [FRONTEND_REDESIGN.md](FRONTEND_REDESIGN.md) and [FRONTEND_DESIGN_SYSTEM.md](FRONTEND_DESIGN_SYSTEM.md).
- English and Bangla translations cover primary navigation and key authentication/patient flows. The localization audit is incomplete. Public metadata is available, but client-rendered discovery pages have SEO limits; see [ARCHITECTURE.md](ARCHITECTURE.md#seo).

The intended role/object permission contract is [PERMISSIONS.md](PERMISSIONS.md); endpoint shapes are [API_CONTRACT.md](API_CONTRACT.md).

## Repository map

```text
AGENTS.md                       Durable instructions for future coding agents
backend/config/                 Django settings, root URLs, ASGI/WSGI
backend/apps/accounts/          Custom user, authentication, profile and recovery
backend/apps/core/              Shared API errors, security middleware and health endpoint
backend/apps/marketplace/       Providers and the marketplace domain, services, API and admin
backend/apps/marketplace/migrations/  Database schema history; never edit old migrations to change deployed schema
backend/apps/marketplace/tests/ Domain/API, permissions, MySQL transaction tests
frontend/src/app/               Routes, shell and route guards
frontend/src/features/           Auth, public pages, patient, provider, visits, queues, messaging, content
frontend/src/api/                Same-origin API/CSRF client
frontend/src/i18n/               English/Bangla messages and locale provider
docker/                          Backend/frontend images, Caddy, expiry and backup scripts
compose.dev.yaml                 MySQL + Django reload + Vite + expiry
compose.prod.yaml                MySQL + Gunicorn + Caddy/static SPA + expiry
docs/                            Operational, security, API and implementation documentation
```

Marketplace business rules are intentionally concentrated in `backend/apps/marketplace/services.py`. API viewsets should select authorized data and call domain services, not duplicate multi-step transaction logic.

## How to run locally

Prerequisites: Docker Desktop/Engine with Linux containers, Compose v2, and enough memory for MySQL and image builds. No host MySQL installation is needed.

```powershell
docker compose -f compose.dev.yaml up --build
```

Open `http://localhost:5173`; API is `http://localhost:5173/api/v1/`, Admin is `http://localhost:5173/admin/`. Migrations run when the backend starts. For repeatable fictional demo accounts/data, in another terminal run:

```powershell
docker compose -f compose.dev.yaml exec backend python manage.py seed_demo
```

The seed creates 20 patients, 10 fictional doctors, 10 fictional centers, 40 catalog listings, sample posts/comments/reactions, and completed doctor/center review data, plus visits, queues, messages, and bookings. Newly created accounts use `DemoOnly!Change2026`; primary accounts are `patient@demo.example`, `doctor@demo.example`, and `center@demo.example`. Read [DEVELOPMENT.md](DEVELOPMENT.md) before relying on seed data. Never use demo credentials/data for production.

Stop with Ctrl+C or `docker compose -f compose.dev.yaml down`. This preserves named volumes. `down --volumes` destroys the local database and uploaded files; only use it when explicitly resetting disposable development data.

## Development workflow for each feature

1. **Orient before editing.** Read this file and root `AGENTS.md`, then `IMPLEMENTATION_STATUS.md`, `OPEN_ISSUES.md`, and the relevant domain documentation. Inspect `git status --short --branch` and `git diff`; identify existing local changes and preserve them.
2. **Trace the current path.** Follow the model, migration, service, serializer, view/URL, permission/queryset, frontend feature/API types, and tests. Search with `rg`; reuse existing conventions and avoid duplicate subsystems.
3. **Define the behavior and security boundary.** State valid roles, owner access, transitions, public/private fields, concurrency needs, and failure responses. Treat every API input as untrusted; the server derives role, ownership, status, fee, and counts.
4. **Implement a vertical slice.** Add model constraints and a new migration when needed; put transaction/integrity rules in services; keep serializers allowlisted and views thin; wire the versioned endpoint; add UI and invalidation/loading/error behavior; update TypeScript, API contract, permissions, and tests.
5. **Test against the right database.** Run focused pytest tests in the Docker backend (MySQL for locking/concurrency). Add tests for unauthorized roles, foreign object IDs, pending/public states, duplicate requests, invalid transitions, and boundary values. A passing SQLite test is not proof of MySQL integrity.
6. **Validate API/UI integration.** Validate OpenAPI, run frontend typecheck/lint/unit tests/build, and exercise an end-to-end workflow where a browser test exists or the change affects a critical user journey.
7. **Review and document.** Inspect the final diff for unrelated edits, secrets, exposed private fields/files, schema drift, and missing docs. Record actual commands/results in `VERIFICATION.md`; update status and open issues. Do not call features complete when only partially tested.

Do not make destructive data resets, mass changes to shared demo/production state, credential rotation, or production deployment as routine feature work. A normal local reseed is additive/idempotent; destructive volume reset is a separate operator decision.

## Useful Docker commands

```powershell
# Services and logs
docker compose -f compose.dev.yaml ps
docker compose -f compose.dev.yaml logs -f backend frontend expiry

# Schema and Django checks
docker compose -f compose.dev.yaml exec backend python manage.py check
docker compose -f compose.dev.yaml exec backend python manage.py makemigrations
docker compose -f compose.dev.yaml exec backend python manage.py migrate
docker compose -f compose.dev.yaml exec backend python manage.py makemigrations --check --dry-run
docker compose -f compose.dev.yaml exec backend python manage.py spectacular --file /tmp/openapi.yaml --validate --fail-on-warn

# Backend lint and tests
docker compose -f compose.dev.yaml exec backend ruff check .
docker compose -f compose.dev.yaml exec backend ruff format --check .
docker compose -f compose.dev.yaml exec backend pytest --cov=apps --cov-report=term-missing --cov-fail-under=85

# Frontend
docker compose -f compose.dev.yaml exec frontend npm run typecheck
docker compose -f compose.dev.yaml exec frontend npm run lint
docker compose -f compose.dev.yaml exec frontend npm test -- --run
docker compose -f compose.dev.yaml exec frontend npm run build
```

Backend tests create a disposable MySQL test database. If permission is missing, follow [TESTING.md](TESTING.md); grant test-schema access to the development account only, never the production runtime account. The coverage threshold is 85%; do not lower it to conceal missing behavior. Browser scripts and test data requirements are documented in [TESTING.md](TESTING.md) and `frontend/package.json`.

## Database and API rules

- Create forward-only migrations; check `makemigrations --check --dry-run` after changes. Keep MySQL behavior in view: InnoDB row locks, unique constraints, and transactions; do not rely on PostgreSQL-only partial indexes.
- Appointment reservations are a separate active-slot table. Slot release/expiration and state transitions must keep reservations and queues synchronized.
- Queue serial assignment and review creation use database uniqueness plus locking/transactions. For new concurrency-sensitive rules, write MySQL tests using concurrent connections.
- Use `select_related`/`prefetch_related` for nested API results; paginate lists. Avoid serializing internal model fields by using explicit serializer fields for public/sensitive resources.
- API changes belong under `/api/v1/`, require OpenAPI validation, and must update `docs/API_CONTRACT.md`. Preserve same-origin session/CSRF behavior; see [API.md](API.md).
- Filter querysets by ownership before serialization. Do not rely on a hidden frontend route or an unguessable ID for authorization. Private file reads require explicit authorized download endpoints.

## Tests and evidence

Tests are evidence only for paths they execute. High-risk areas include authentication/privilege escalation, booking double-submit and overlap, queue serial/state transitions, center-specific ownership, private message membership, clinical records, and moderation. Run the focused test first; broaden when code changes risk adjacent features. Use MySQL for critical transaction behavior.

Latest comprehensive historical evidence and current per-feature checks are in [VERIFICATION.md](VERIFICATION.md). The backend full suite previously passed with 82 tests and 88% coverage before later additions; do not assume that percentage remains current without rerunning it. Diagnostic-center review tests were separately rerun on MySQL after addition. Browser E2E covers only documented workflows and is not full acceptance coverage.

## Production workflow and launch boundaries

Production is not the development stack with `DEBUG=False`. Read [DEPLOYMENT.md](DEPLOYMENT.md), [DOCKER.md](DOCKER.md), [BACKUP_RESTORE.md](BACKUP_RESTORE.md), and [SECURITY.md](SECURITY.md). Configure real domain/DNS, environment secrets, SMTP, persistent protected storage, TLS, backups, monitoring, migration/rollback steps, and an operator. Validate Compose/builds with production placeholders, then run `migrate` explicitly once per release before app processes serve traffic.

Real service requires off-host encrypted backups and restore drills, infrastructure encryption and alerting, scanning/quarantine decisions, operational verification/moderation, independent security assessment, and qualified Bangladesh legal, healthcare, and privacy review. No code check in this repository substitutes for those reviews.

## Current known limitations

- Full acceptance journeys A–F have not all been exercised in browser E2E. Full message provider-pair, medical record/review completion, and center service completion journeys remain candidates for E2E coverage.
- Profile images are public immediately; approval/moderation is absent. Credential uploads support sanitized images only; PDF/general document scanning and quarantine need an operational design.
- Retention configuration exists without a complete deletion/retention execution workflow. Localization and all administration flows still need audit.
- Client-rendered SPA SEO is limited. Queue waits and report turnaround are estimates. Messages use polling. BMDC checks are manual; report delivery is not implemented.
- Production TLS/DNS/SMTP, encryption at rest, malware scanning, off-host recovery, load/capacity, external monitoring, and legal/security assessments are not verified by local Docker builds.

Keep this list synchronized with [OPEN_ISSUES.md](OPEN_ISSUES.md) and the implementation checklist.
