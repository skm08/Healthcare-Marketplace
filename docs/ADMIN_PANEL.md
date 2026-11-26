# Django administration panel

## Architecture and dependencies

The administration control center is Django Admin at `/admin/`, themed with Django Unfold. It remains part of the existing Django modular monolith; the React application, DRF APIs, account model, domain services, and patient-facing workflows are unchanged. `django-unfold==0.110.0` is pinned in `backend/requirements.in` and `backend/requirements.lock`. [Current PyPI metadata](https://pypi.org/project/django-unfold/) declares Django 5.2 support. The app ordering, site integration, and dashboard extension follow [official Unfold installation](https://unfoldadmin.com/docs/installation/quickstart/), [dashboard](https://unfoldadmin.com/docs/configuration/dashboard/), [settings](https://unfoldadmin.com/docs/configuration/settings/), [custom site](https://unfoldadmin.com/docs/configuration/custom-sites/), and [inline](https://unfoldadmin.com/docs/inlines/introduction/) guidance. Unfold is installed before the Django admin app, and `apps.core.admin_config.HealthcareAdminConfig` selects the supported `UnfoldAdminSite` while retaining the project's existing `admin.site` registrations. Model admins use Unfold's `ModelAdmin`, including the custom user and group admins.

Brand name, teal color palette, sidebar, date range, and custom CSS are in `backend/config/settings.py` and `backend/apps/core/static/admin/css/healthcare-admin.css`. Replace the logo/site title/theme values there when the final product branding is ready. Unfold supplies responsive admin layouts and its light/dark theme switch; the dashboard's cards, bars, filters, and tables reflow for narrow screens. The dashboard template is `backend/templates/admin/index.html` and aggregate calculations are in `apps.core.admin_dashboard.dashboard_callback`.

## Dashboard metrics

All values are ORM queries over existing records; no model, data seeding, or fake metric was added. The dashboard callback returns only metric families granted to the current staff account:

- `accounts.view_user`: patient, doctor, center, active, suspended counts, and new-account trend.
- `marketplace.verify_provider`: pending doctor/center approvals, approved providers, verification-state trend, and a short pending-provider list.
- Operations view permissions: today's doctor/diagnostic bookings, requested/completed/cancelled counts, queues by provider type and pause state, consultation trend, and diagnostic trend.
- Content moderation permissions: published/pending posts, unresolved public-content reports, and report IDs/post IDs (no report text).
- Conversation view permission: unresolved messaging-report count only.
- Audit view permission: recent audit metadata only.
- Advertisement view permission: currently active campaign count.

Trend buttons switch between the last 7 and 30 local dates. Data points are grouped by date in the database. Dashboard widgets never query clinical-record contents, diagnoses, prescriptions, message bodies, or message-report text. A staff user with no domain view permissions sees an informational empty state.

## Sidebar and access model

Unfold navigation uses permission callbacks in `apps.core.admin_navigation`. This controls visibility only; each admin class separately checks Django permissions. The User model's regular public roles remain patient, doctor, and center. Staff flags, groups, and superuser access are internal privileges.

| Staff group | Access |
| --- | --- |
| Provider Verification Staff | Provider profile review and authorized credential download through the existing private API endpoint |
| Operations Staff | User status management, read-only booking/test/queue/conversation metadata |
| Content Moderator | Status/publication moderation for posts, comments, doctor reviews, center reviews, and public-content reports |
| Advertisement Manager | Create and edit campaigns; deletion is disabled |
| Security/Audit Reviewer | Audit metadata, conversation metadata, and public report metadata |
| Superuser | Full Django administration and staff/group provisioning |

Provision/update the named groups after migrations with `python manage.py setup_admin_groups`. It is safe to rerun; it synchronizes only those named groups' permissions. Assign groups to individual staff accounts in Django Admin as a superuser. The command does not create staff accounts or grant `is_staff`; create an initial superuser with `createsuperuser`, then grant staff status and a least-privilege group through a protected administrative process. Do not use a marketplace account or public registration to grant administrative access.

The custom user admin hides staff/superuser/group/permission fields from ordinary staff. Operations Staff can only suspend or reactivate non-staff marketplace accounts; they cannot edit roles, identities, authentication secrets, permissions, or their own account status. Account detail forms are read-only for Operations Staff; status changes must use a confirmation page and write metadata-only `AuditEvent` entries. Superuser creation, group changes, and privileged role changes remain superuser-only.

## Provider verification

Provider Verification Staff see doctors and diagnostic centers in the existing `ProviderProfile` table. Filter by account type, verification state, district, and active state; search by name, account email, BMDC number, or specialty. The profile's identity/qualification fields and experience history inline are read-only. A confirmation checkbox is required when the verification state changes. Saving locks and rereads the provider row, writes only the state, and calls the existing audit helper with the acting staff account and resulting status. This preserves the existing row-locking behavior and avoids overwriting concurrent provider edits.

Credential rows expose no public storage path or file field. The “Open authorized document” link invokes the existing `/api/v1/credentials/{id}/download/` authorization endpoint; only verification staff with the domain permission may download a private credential. Uploading a credential never approves a provider automatically. The current schema has no structured decision-reason/history model; decisions are represented by actor, action, object reference, status, and timestamp in `AuditEvent`. A separate correction-request/reason workflow would require a reviewed model/API policy change and is not fabricated here.

## Operations and queues

Appointment and diagnostic booking admin pages are read-only. They display booking IDs, patient numeric references, provider/chamber/test, schedule, booking-time price where relevant, status, and timestamps. No status correction UI is provided, so admin cannot bypass central transition services or alter reservation integrity.

Queue admins are also read-only. Queue list rows show queue type, pause state, aggregated waiting and active-service entry counts, most recent entry update, and a stale/recent label based on `QUEUE_FRESHNESS_MINUTES`. Stale queues are explicitly labeled; no wait estimate is presented as current. Patient identity is limited to numeric references and queue actions continue through the validated REST service.

## Moderation and ads

The moderation admins make source content/author linkage read-only and limit editable fields to the existing publication/moderation state. State changes lock and reread the row and write an audit event. There are no bulk status actions. Post/review text is rendered as ordinary escaped Django form content; public images are not embedded as raw HTML in the admin. General moderators see public-content reports only. Conversation-linked abuse reports are excluded from the report-detail queryset because complaint text can itself contain private communications or clinical information; the dashboard displays their unresolved count only.

Advertisement forms reuse the existing image re-encoding validation, check start/end ordering and HTTP(S) destinations, support placement/date filters and provide campaign state labels. Ads are not targeted from patient data. Ads are kept as audit/history records; delete is disabled. Public placements remain visibly sponsored through the existing API/frontend behavior.

## Private data boundary

`MedicalRecord`, `RecordRevision`, and `Message` have no Django Admin registration. Conversation administration is metadata-only: participant account IDs, creation time, last activity, and an unresolved-report flag. Searches and dashboard widgets do not read or display message bodies. Credentials remain private and only use the existing authorized download route. Audit event screens display staff/account IDs and action/object references without clinical contents. No clinical-record export or unrestricted staff support interface has been added.

The current audit table is not an immutable external log, and the application does not provide an audited exceptional clinical-support access workflow. Keep clinical contents outside ordinary admin. Apply MFA or an upstream identity-aware admin gateway, network restrictions, staff access reviews, secure audit retention, independent security testing, and qualified Bangladesh legal/privacy review before any real patient data is handled.

## Development and production

Development uses `docker compose -f compose.dev.yaml up --build`; migrations run on backend startup. Access `/admin/` through `http://localhost:5173/admin/`. Create a superuser with `docker compose -f compose.dev.yaml exec backend python manage.py createsuperuser`. For optional staff groups, run `docker compose -f compose.dev.yaml exec backend python manage.py setup_admin_groups` and assign them as superuser. Django's development static-file finder serves Unfold assets; run `collectstatic` to verify the production asset manifest.

Production uses the existing Caddy same-origin route for `/admin/*` to Gunicorn and `/static/*` to the shared static volume. Before deployment, build with the production Compose file, run migrations once, then run `collectstatic` as described in [DEPLOYMENT.md](DEPLOYMENT.md). Do not run migrations concurrently in multiple app replicas. Verify the admin theme, static files, CSRF, secure cookies, and authorized credential download over the configured HTTPS domain.

## Limitations and follow-up

- No automated BMDC or center-license lookup; authorized staff review submitted evidence manually.
- No structured decision reason, correction-request case, or immutable verification history model exists today.
- Messaging abuse cases expose metadata only; a content-review workflow would require purpose, least-privilege access, audit and legal-policy design.
- The home dashboard is an administrative SPA-free Django page, but high-volume installations will need query-cost monitoring and possibly database indexes/materialized reporting designed from measured workload.
- Admin browser behavior, mobile layout, and dark-mode styling should be regression-checked in the target production browser before launch.

See [PERMISSIONS.md](PERMISSIONS.md), [SECURITY.md](SECURITY.md), [DEPLOYMENT.md](DEPLOYMENT.md), and [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for the full trust boundary and current executed verification evidence.
