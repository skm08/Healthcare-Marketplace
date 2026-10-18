# Frontend

React, TypeScript and Vite serve the SPA. TanStack Query owns server state and React Router handles URL navigation. Styling uses Tailwind's Vite integration plus the shared CSS design system. Package versions and the npm lockfile are pinned.

## Docker development and verification

From the repository root:

```sh
docker compose -f compose.dev.yaml up --build
docker compose -f compose.dev.yaml exec frontend npm run typecheck
docker compose -f compose.dev.yaml exec frontend npm run lint
docker compose -f compose.dev.yaml exec frontend npm test
docker compose -f compose.dev.yaml exec frontend npm run build
```

The UI is at http://localhost:5173. Vite proxies `/api/`, `/admin/`, `/media/`, and `/static/` to Django. Production uses a single HTTPS origin through Caddy.

The Playwright foundation journey exercises actual registration, login, profile updates, password change, logout, a protected route, mobile layout, Bangla authentication and invalid recovery links. It requires the running development backend with email verification disabled. It creates a uniquely named fictional account in the development database.

```sh
docker compose -f compose.dev.yaml run --rm --no-deps frontend sh -c 'apk add --no-cache chromium && PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium-browser PLAYWRIGHT_BASE_URL=http://frontend:5173 npm run test:e2e'
```

Alternatively install Playwright's supported Chromium on a local development machine with `npx playwright install chromium`, then use `npm run test:e2e` against the Docker-hosted stack. Browser traces and failure screenshots are excluded from Git and may include fictional account values; never run these tests against real patient data.

## Authentication

The client requests `/api/v1/auth/csrf/` before anonymous mutations. Cookies accompany every API request. Each mutation reads the latest CSRF cookie, including the rotated cookie after login; credentials are never stored in localStorage. A failed CSRF bootstrap prevents the mutation. Django remains authoritative for all permissions.

Registration creates an account but does not automatically log it in. `/reset-password?uid=...&token=...` and `/verify-email?token=...` match Django's emailed URLs. Email confirmation requires an explicit POST. Recovery/resend responses are non-enumerating. Provider document verification remains distinct from email verification. Protected routes distinguish an unavailable API from an expired session. Logout clears private query caches after the server confirms success; login discards previous account data before refreshing the authenticated user.

## Implementation status

Foundation authentication has focused tests. Other existing feature pages are preserved implementation work and require contract reconciliation and full journey testing before completion claims. Known later-stage gaps include messaging `image_url`/`unread` field integration, incremental-message pagination, complete per-feature localization, and full provider/booking/queue/content end-to-end coverage. UI route availability is not proof that these workflows are complete. See the root implementation status and open issues documents for the current gate.

## Rendering and accessibility

Routes load lazily. Forms have associated labels, native validation, autocomplete hints, described help, error announcements and submission states. Both primary authentication and patient navigation have English/Bangla translations. Dates are displayed in Asia/Dhaka and money in BDT.

This is a client-rendered SPA. Public routes have meaningful URLs and metadata, but discovery SEO remains limited. When public acquisition becomes important, add a build-time prerender job for public provider/directory pages or a React Router server-rendered public layer while preserving Django's API and session authority. Never prerender authenticated or private data.
