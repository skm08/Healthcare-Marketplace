# Architecture

## Boundaries

The system is a modular monolith. `apps.accounts` owns authentication, the three account roles, and identity/session rules. `apps.marketplace` groups provider profiles, appointments, diagnostics, queues, messages, clinical records, public content, and advertising to keep the initial application count manageable. Its services own transactional rules; views select authorized querysets and validate serializer inputs. React handles rendering and form interaction, never authoritative permissions or calculated prices.

Production traffic flows through Caddy: `/api/v1/` and `/admin/` reach Gunicorn/Django; `/static/` serves collected Django assets; `/media/public/` serves deliberately public images; all other application routes fall back to the compiled SPA. `/media/private/` is blocked, and its storage volume is not mounted into Caddy. Public and private file paths are separate even on a single server.

MySQL 8.4 uses InnoDB, utf8mb4, relational foreign keys and transactions. UTC-aware timestamps are persisted; booking inputs and user-visible times use Asia/Dhaka. Django owns sessions, CSRF, state transitions, concurrency controls, access auditing, verification, and booking snapshots. Cookie authentication is same-origin; the development Vite proxy preserves that architecture.

## Background work

An independent lightweight expiry process runs `expire_reservations` every minute. Pending reservations expire even when no users visit the application. It does not run migrations. Start a single process initially; the database transition logic must remain safe if an operator accidentally starts two. Failures go to stderr/stdout and need deployment monitoring.

## Security boundaries

Public directories show only intentionally published profile information. Credentials require authorized download endpoints. Doctors author clinical records only against their eligible completed consultations. Patients read their own records; unrelated doctors and diagnostic centers have no clinical access. Staff status is not automatic clinical permission. Conversations authorize membership for every read/write. Advertising never receives clinical or messaging data.

## Scaling path

1. Move MySQL to a managed service with encrypted volumes, monitored replication, and private connectivity.
2. Replace the file storage backend with private/public object-storage buckets, signed downloads, and malware quarantine.
3. Run multiple stateless Gunicorn instances using the shared database session store and shared media storage.
4. Introduce a worker queue only when email, scanning, exports, or scheduled work justify it; a shared cache/Redis can then enforce distributed limits and caching.
5. Replace polling with authorized WebSockets only after measuring load and designing reconnect/backpressure behavior.
6. Add external load balancing, centralized redacted observability, and documented restore drills before increasing availability claims.

## SEO

Public pages have stable client routes. A client-rendered SPA does not provide complete server-rendered discovery content to all crawlers. If organic search becomes important, prerender only public directory/detail/content routes at publication time, generate a sitemap, and invalidate pages when provider verification changes. A later server-rendered React layer can consume the same public API; private dashboards and clinical data must never enter prerender caches.

## Technology references

- [Docker Compose startup health dependencies](https://docs.docker.com/compose/how-tos/startup-order/)
- [Caddy mutually exclusive handle routes](https://caddyserver.com/docs/caddyfile/directives/handle)
- [Caddy reverse proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy)
- [Django supported releases](https://www.djangoproject.com/download/) — implementation resolved Django 5.2.18 LTS.
- [Django REST Framework 3.16 Django 5.2 support](https://www.django-rest-framework.org/community/3.16-announcement/)
- [django-axes authentication integration](https://django-axes.readthedocs.io/en/stable/2_installation.html)
- [Django CSRF AJAX flow](https://docs.djangoproject.com/en/5.2/howto/csrf/)

Dependency versions and API compatibility are verified during implementation; dependency lockfiles are the installation source of truth. Container base image minor tags receive patches but are not immutable digests; pin tested image digests in a release manifest for reproducible production rollbacks.
