# Frontend redesign implementation notes

## Scope

The redesigned React SPA keeps the existing Django REST API, MySQL data, React Router route set, TanStack Query cache, and cookie/CSRF client. Existing data drives all new provider, center, rating, and diagnostic-test sections. No artificial doctor list, ratings, testimonials, usage metrics, payment flow, or verification claim was added.

## Current route inventory

| Route group | Routes | Current visual treatment |
| --- | --- | --- |
| Public marketplace | `/`, `/doctors`, `/doctors/:id`, `/centers`, `/centers/:id`, `/tests`, `/feed` | New responsive shell, refreshed cards and controls; homepage and provider/test discovery received dedicated design updates. |
| Authentication | `/login`, `/register`, password reset and email verification routes | Existing session/CSRF workflows preserved; shared form, button, card, responsive and Bangla/English styling applies. |
| Patient | `/dashboard`, `/profile`, `/appointments`, `/bookings`, `/queues`, `/records`, `/messages` | Role-aware dashboard actions and care metrics; authenticated role shell, navigation, and responsive shared patterns. Other workflows retain their existing forms and API behavior. |
| Doctor | `/dashboard`, `/appointments`, `/queues`, `/records`, `/messages`, `/manage` | Role-aware practice metrics, activity, and shortcuts; sidebar exposes doctor-appropriate routes. Appointment, queue, record, message, and management workflows still need detailed route-by-route review. |
| Diagnostic center | `/dashboard`, `/bookings`, `/queues`, `/messages`, `/manage` | Center-specific tests, booking, queue, and unread-message metrics; navigation omits patient clinical records and doctor appointments. Management workflows still need detailed review. |
| Information | `/about`, `/contact`, `/privacy`, `/terms` | Existing factual/legal-review copy retained in the shared public shell. |

The backend continues to enforce every permission. Frontend role guards and navigation improve task clarity only. Users cannot gain API access by changing the client.

## Behavior retained or improved

- Doctor discovery sends backend-supported name/specialty/chamber-location search, district, maximum fee, and availability-date parameters and asks for approved profiles. Search filters and pagination are represented in the URL.
- Diagnostic-center directory still uses verified provider data. `/tests` is now a test-catalog page backed by the existing public `tests/` endpoint, with supported name/category search and center filtering. Test price and report-turnaround snapshots are displayed with BDT and clear estimate language; booking continues through the linked center profile.
- Public cards show verification badges only when the API says the profile is approved. Rating stars/counts appear only when the API reports published reviews.
- Homepage specialty, provider, center, test, and sponsored sections use the existing endpoints. No mock fallback data is rendered.
- Patient, doctor, and diagnostic-center dashboards use the existing aggregate dashboard response to show role-appropriate metrics, quick links, and recent booking/appointment activity. Count values are server-derived; no client-invented usage totals are shown.
- Mobile navigation and doctor/diagnostic filters have keyboard-operable disclosure controls. Page-width checks run at 360/390/768/1024/1440 pixels.

## Remaining work

This pass refreshes the shared surfaces and discovery workflows but does not yet constitute complete route-by-route product acceptance. In particular, every appointment transition, queue-management action, messaging state, record correction, provider editor, community interaction, translated error, loading and empty state still needs more focused UX review and browser coverage. SEO remains constrained by the existing client-rendered Vite SPA; no server rendering or prerendering was added.

## Local development and verification

Run the same development stack described in [DEVELOPMENT.md](DEVELOPMENT.md):

```powershell
docker compose -f compose.dev.yaml up --build
docker compose -f compose.dev.yaml exec frontend npm run typecheck
docker compose -f compose.dev.yaml exec frontend npm run lint
docker compose -f compose.dev.yaml exec frontend npm test -- --run --maxWorkers=1
```

The responsive Playwright test can run with the existing Playwright image and Docker network. Actual commands and results for this implementation are recorded in [VERIFICATION.md](VERIFICATION.md); older full-suite results are historical and should not be reused as current verification.
