# REST API

The API is same-origin under `/api/v1/`. The detailed endpoint and payload contract is maintained in [API_CONTRACT.md](API_CONTRACT.md); the generated OpenAPI schema provides machine-readable request/response definitions.

```sh
docker compose -f compose.dev.yaml exec backend python manage.py spectacular --file schema.yaml --validate
```

Schema validation is part of CI; schema existence is not proof that every authorization branch is exercised. Compare generated schemas with frontend types when changing payloads.

## Session and CSRF flow

1. Request the CSRF bootstrap endpoint with `credentials: 'include'` before submitting a login/registration form.
2. Send the returned CSRF token (or the CSRF cookie value exposed by Django for this purpose) in `X-CSRFToken` on every unsafe request.
3. POST login using credentials inclusion. Django establishes an HttpOnly session cookie and may rotate the CSRF token; refresh the frontend token after login.
4. Call the current-user endpoint to restore session state on page load.
5. POST logout with CSRF, then invalidate private query caches. Never store passwords, session IDs, or authentication tokens in localStorage.

Vite proxies API/admin/media requests to Django in development. Caddy serves both SPA and API under the operator's HTTPS domain in production. No cross-origin credential architecture or JWT is introduced.

## Conventions

Lists paginate with DRF's count/next/previous/results envelope unless an explicitly documented specialized endpoint returns a compact response. Use explicit filters for directories, bookings, and ownership views. Use POST for lifecycle actions rather than arbitrary client assignment of statuses, fees, serials, or verification. Validation errors use 400; unauthenticated/session-denied access follows DRF behavior; object access commonly uses 403/404 without private contents; throttled requests use 429.

Datetime inputs use ISO 8601 with an explicit offset. Display Asia/Dhaka locally. Monetary values are decimal BDT strings. Read-only fields and nested user identity are never mass-assigned from client input. Image upload requests use multipart form data and CSRF. Private credential download endpoints verify authorization before opening storage.

Queues and open message threads use polling; the browser should suspend unnecessary polling when hidden. Incremental message fetches use a cursor/last-seen identifier where supported to avoid re-downloading full history. Queue estimates include freshness and update timestamps; unavailable estimates must remain unavailable rather than silently showing zero.
