# Implementation status

## Premium React frontend redesign — 2026-10-21 (Asia/Dhaka)

- Refreshed the public shell, shared design tokens, provider cards, homepage discovery sections, doctor/center search layouts, diagnostic test catalog, profile header, form controls, cards, buttons, badges, authenticated account shell, and responsive mobile navigation. Existing React routes, DRF contracts, and session/CSRF authentication remain in place.
- Added role-specific in-app navigation and route guards: patient, doctor, and diagnostic-center menu items are distinct, and patient-only clinical history is not linked from diagnostic-center accounts. Django remains the security authority.
- Public homepage/directory cards use real approved provider and diagnostic test APIs. Search uses backend-supported parameters; doctor results explicitly request `verified=true`; district options come from the existing districts endpoint. The interface only shows verified badges when the API reports approval and only shows ratings when API rating counts exist.
- Added English/Bangla translations for the redesigned shared shell, homepage discovery, FAQ, and directory/catalog workflows. The locale choice is remembered as a non-sensitive display preference. Other existing feature modules retain some English-only copy and require a full localization audit.
- Reworked the patient, doctor, and diagnostic-center dashboard surfaces with role-specific API-backed metrics, quick actions, and recent activity. The medical-record action remains patient/doctor-only in the existing navigation; center dashboards show platform-listed tests and completed bookings.
- Added responsive Playwright viewport checks at 360, 390, 768, 1024, and 1440 pixels, public mobile navigation/filter checks, role-navigation tests, three role-specific dashboard tests, directory filter tests, a diagnostic catalog test, and mobile/desktop doctor-dashboard smoke checks. Screenshot artifacts from the passing responsive run are ignored under `frontend/test-results/`.
- No new frontend runtime dependency was added; existing Lucide React, React Router, TanStack Query, Tailwind, Vitest, Testing Library, and Playwright are reused.
- Remaining scope: route-specific refinements for appointment lifecycle, queues, messaging, clinical-record editing, provider management, community interactions, and all language-sensitive form/error copy still need broader interaction and visual acceptance. The current browser run uses empty/fictional test-only API fixtures and is a layout smoke test, not an integrated live-data workflow. This is a substantial shared/public/dashboard redesign, not a claim that every listed product interaction has received independent UX acceptance.

See [FRONTEND_DESIGN_SYSTEM.md](FRONTEND_DESIGN_SYSTEM.md), [FRONTEND_REDESIGN.md](FRONTEND_REDESIGN.md), and executed checks in [VERIFICATION.md](VERIFICATION.md).

## Django Admin / Unfold upgrade — 2026-10-21 (Asia/Dhaka)

- Added and pinned `django-unfold==0.110.0`, which declares Django 5.2 compatibility. The project uses Unfold's supported app ordering, `UnfoldAdminSite`, model admins, dashboard callback, sidebar permission callbacks, theme settings, and inline API.
- Replaced the default admin landing content with a responsive operations dashboard. Cards and date-grouped 7/30-day charts derive from existing users, provider profiles, appointments, diagnostic bookings, queues, posts/reports, audit events, and ads. Values and worklists are hidden unless the staff account has the relevant Django permission.
- Added provider, account, booking, queue, conversation-metadata, moderation, advertisement, social metadata, and audit list/detail experiences. Provider approval uses a confirmation checkbox, row lock, narrow status update, and actor audit event. Operations account suspension/reactivation is confirmation-page-only and audited. Bookings and queues are read-only.
- Kept `MedicalRecord`, `RecordRevision`, and `Message` unregistered. Conversation admin shows only participant account IDs, timestamps, and unresolved-report metadata. Conversation-linked complaint text is excluded from general moderation admin. Credential document access still uses the existing authorized download endpoint.
- Added `accounts.0002_alter_user_options` for the custom account-status permission. This is an options/permission migration; it does not alter or delete user tables or data. Added idempotent `setup_admin_groups` command for the least-privilege verification, operations, content, ads, and audit groups.
- Added focused MySQL tests for admin authentication, model permissions, status actions, verification decisions/audits, dashboard counts, clinical/message privacy, campaign validation, and group provisioning. Current admin + provider verification test result: 16 passed; one pre-existing Django URLField transitional warning. No full-project regression suite or admin Playwright suite was run in this change.
- Development backend image, migration, Django check, migration-drift check, `collectstatic`, custom/Unfold static HTTP requests, and admin sign-in page branding were checked. Production Compose validated, production images built, Caddy config validated with synthetic host/email, and Django deployment checks passed with synthetic secure settings. This is not a live production deployment or dashboard E2E screenshot.
- Remaining admin limitations: no persisted rejection/suspension reason or correction-request case exists in the domain model; conversation abuse review remains metadata-only; authenticated dashboard mobile/filter/theme browser coverage is still pending. See [ADMIN_PANEL.md](ADMIN_PANEL.md) and [OPEN_ISSUES.md](OPEN_ISSUES.md).

Status vocabulary: **implemented** means source exists; **verified** requires an executed passing check; **partial** means a required portion remains; **pending** means work or evidence is not yet complete. No overall completion claim is made until all user acceptance gates pass.

## Continuation audit — 2026-10-18 (Asia/Dhaka)

The existing repository is preserved. Git has no commits yet; application files are untracked, not discarded or regenerated. No complete feature area is claimed solely from source inspection. The full backend suite and coverage gate pass on MySQL, frontend unit and build checks pass, and browser E2E now exercises registration/profile, appointment request/confirmation, and diagnostic request/confirmation. Work continued on provider verification, booking/queue integrity, messaging, and clinical records.

- Custom accounts, session/CSRF endpoints, password recovery/change, email verification, provider resources, appointment/reservation services, diagnostic services, queues, private messaging, clinical revisions, moderation and advertisements have source implementations.
- The full backend suite passes: 82 tests against MySQL, 88% aggregate coverage. Frontend unit tests (29), typecheck, lint, production bundle, and all 5 Playwright tests pass together. Browser coverage includes auth/profile/password, appointment/diagnostic request-confirmation, and patient-doctor messaging/unread state; it does not cover every acceptance journey.
- MySQL 8.4 is healthy; development Compose reports healthy services; the homepage and proxied health endpoint returned HTTP 200. Migrations apply, `makemigrations --check --dry-run` detects no changes, and schema generation passes without warnings.
- Production Compose validates, all production images build, Caddy validates with required domain and ACME email set, and Django deployment checks pass under synthetic secure settings. This is image/config validation, not a live TLS deployment.
- Fixed stale provider profile/admin update races: self-edits lock and re-read provider rows, identity edits reset verification to pending, verification is not user-writable, and admin saves only the verification field on a locked current row. Three MySQL regressions pass.
- A two-patient same-slot MySQL concurrency test passes; exactly one reservation is persisted. Appointment expiry and terminal booking transitions synchronize existing queue entries. Diagnostic check-in now allocates a serial through the queue service; a doctor's active capacity is shared across chambers for the service date. Focused MySQL regressions pass.
- Clinical record creation/audit and correction/revision/audit are atomic and re-check doctor approval under locks. Messaging has monotonic message-ID read cursors, accurate `unread_count`, and authorized image URLs; MySQL API tests cover key access and state paths.
- Browser E2E exposed Vite and Django development host/CSRF allowlist issues for the Compose hostname; the specific `frontend` host is now allowed in development. Added and passed appointment, diagnostic booking, and messaging browser journeys. The visit UI now hides check-in and service actions before the scheduled local service date; verified against Playwright. All five browser tests pass together after resetting development-only throttle state between repeated local test runs.
- Prior domain SQLite run reported 24 passes and one failure: a fixture string fee was compared with a database Decimal. This is historical fallback evidence, not MySQL concurrency proof.

Current sequence: continue testing remaining authorization/content/profile-image requirements and acceptance journeys A–F. Production image/config checks are not a live deployment or independent launch approval.

| Stage | Implementation | Verification |
| --- | --- | --- |
| 1. Foundation, custom accounts, session/CSRF, development Docker | Implemented; broader journey acceptance pending | 31 auth tests in focused suite; 82-test full backend suite; 29 frontend unit tests; 5 browser tests; development stack and migrations pass. |
| 2. Doctor profiles, credentials, experience, chambers, schedules | Implemented; broad acceptance pending | API tests cover filters, slots, profile ownership, schedule conflict, credential upload/private download, and verification locks. |
| 3. Appointments, central transitions, overlap/expiry protection | Implemented; check-in/completion full journey pending | Booking/transition tests pass on MySQL, including concurrent same-slot protection and queue synchronization. Browser tests cover patient request, provider confirmation, and future-date action visibility. |
| 4. Diagnostic catalog/bookings and dashboards | Implemented; check-in/completion full journey pending | Diagnostic API test covers listing, snapshot, cross-center denial, check-in queue, service, and completion. Browser tests cover patient booking, center confirmation, and future-date action visibility. |
| 5. Doctor/diagnostic queues and estimates | Implemented; load/edge acceptance pending | Queue tests cover serials, estimates, authorization, diagnostic check-in, terminal sync, and cross-chamber capacity. |
| 6. Private conversations and polling | Implemented; provider-pair and abuse/load acceptance pending | API tests cover participant checks, text/image exchange, incremental fetch, read cursors, dashboard unread counts, and image download; Playwright covers patient-doctor text exchange and unread state. |
| 7. Clinical records, corrections, audit, reviews | Implemented; full journey and retention policy workflow pending | Tests cover create/rollback, corrections/revisions, patient ownership, center denial, access audit, and eligible review creation. |
| 8. Posts, social interactions, sponsored placements | Implemented; moderation/admin acceptance pending | API tests cover owner access, post removal, doctor reactions/comments/reporting, sponsored ad filtering, and review creation. |
| 9. Production images, CI, localization, docs, security checks | In progress | 88% backend coverage, all current tests pass, prod images rebuild, schema/Ruff/security checks pass, and all 5 E2E tests pass. Full A–F browser workflows and independent launch reviews remain. |

## Acceptance gates

- [x] Development Docker builds and starts all services.
- [x] Production images build and Compose validates.
- [x] Django starts and migrations apply against MySQL.
- [x] Main APIs and frontend compile; API auth coverage is still not exhaustive.
- [ ] Scenarios A–F pass end-to-end; browser acceptance covers portions of A and B (request/confirmation) and C (patient-doctor text exchange/unread state). MySQL API tests cover additional lifecycle and authorization paths.
- [x] Backend automated tests and MySQL concurrency tests pass (82 tests).
- [x] Frontend unit tests and browser smoke tests pass (29 + 5 tests).
- [x] Meaningful backend coverage reaches 85% (88% measured).
- [x] Django deployment checks and schema validation pass.
- [x] Known limitations and launch requirements documented; independent final security review remains a launch requirement.
- [x] Development/production Compose sources and required documentation created.

Detailed evidence: [VERIFICATION.md](VERIFICATION.md). Remaining work: [OPEN_ISSUES.md](OPEN_ISSUES.md). Update this file from actual results rather than planned checks.

## Diagnostic-center reviews and developer handoff — 2026-10-19 (Asia/Dhaka)

- Added `DiagnosticReview`, linked one-to-one to a diagnostic booking, with a forward migration. Patients may submit only for their own completed booking. Booking row locking and the unique relation prevent duplicate review submission; the API rejects non-patient roles and does not accept client-supplied status.
- Added `diagnostic-reviews/`: published reviews are public for approved, active centers; patients may read their own pending review. Django Admin can moderate. Center provider profiles aggregate approved diagnostic review ratings.
- Added the patient booking-page review action and diagnostic-center profile reviews/rating display. The demo seed now creates two published center reviews per demo center, each backed by a completed booking.
- This development session passed 3 focused MySQL diagnostic-review tests. The seed ran successfully and a database query verified 20 published center reviews linked to 20 completed demo bookings. Frontend typecheck, lint, all 29 unit tests, and production build passed. Django system check, OpenAPI validation, migration drift check, and Ruff check/format passed. See the timestamped evidence in [VERIFICATION.md](VERIFICATION.md).
- The full backend suite and coverage gate were not rerun after adding diagnostic reviews. The earlier 82-test/88% result remains historical evidence only, not the current total or coverage.
- A durable AI/developer workflow and feature inventory are in [PROJECT_GUIDE.md](PROJECT_GUIDE.md); repository-level agent instructions are in [AGENTS.md](../AGENTS.md).
