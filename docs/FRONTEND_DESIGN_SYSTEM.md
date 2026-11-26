# Frontend design system

The redesign extends the existing React/Vite application. It does not replace routes, query caching, authentication, or API behavior.

## Tokens and typography

`frontend/src/styles/redesign.css` defines the `--hm-*` tokens used by the refreshed surfaces: deep teal `#0F766E`, darker teal hover, blue accent, slate text, pale slate canvas, white cards, soft borders, semantic success/warning/error colors, a consistent 16px card radius, and a restrained shadow. `frontend/src/styles/index.css` remains the base and legacy component stylesheet; `redesign.css` is imported after it in `frontend/src/main.tsx` to layer focused overrides on shared pages.

The font stack prefers Inter and Noto Sans Bengali when installed, then system UI fonts. Bengali copy uses the same readable line-height and can fall back to the system Bengali glyph set. No remote font download or image host is required.

## Shared patterns

Reusable UI stays in `frontend/src/components/`:

- `ui.tsx`: provider card, badge, page heading, empty/loading/error states, pagination.
- `Form.tsx`: accessible labels, helper text, backend errors, pending state, and success state.
- `app/App.tsx`: public navigation/footer, role-specific workspace navigation, protected route boundary, and compact mobile menu.

New page-level patterns include the responsive directory filter disclosure, diagnostic test catalog cards, homepage specialty links, provider verification badge, review summary, and FAQ disclosure. Existing appointment, queue, message, record, and provider-management features continue using their existing API-integrated components and receive the shared card, form, button, status, and layout styling.

## Responsive behavior and accessibility

The shared stylesheet includes responsive changes for navigation, filters, provider cards, diagnostic catalog cards, workspace side navigation, messaging, and forms. A mobile menu uses an explicit label, `aria-expanded`, and `aria-controls`. Mobile directory filters announce their expanded state. Keyboard focus remains visible; reduced-motion preferences are respected; native `details`/`summary` are used for FAQ disclosures.

The Playwright responsive check measures page width at 360, 390, 768, 1024, and 1440 CSS pixels and exercises mobile navigation. It is a focused layout check, not a WCAG 2.2 AA certification or a full browser audit of every route.

## Dependencies

No UI dependencies were added. The project already uses Lucide React for icons, Tailwind CSS 4 for utilities, React Router for navigation, TanStack Query for API state, Vitest/Testing Library for component tests, and Playwright for browser tests.

## Language and formatting

English remains the default locale. Bangla and English content for the shared navigation, homepage, provider discovery, diagnostics, and key FAQs is in `frontend/src/i18n/index.tsx`. The language preference is saved in `localStorage` as a display-only preference; authentication remains in Django sessions/HttpOnly cookies. Currency and date helpers continue to format BDT and Dhaka-local timestamps through `frontend/src/utils/format.ts`.

Several existing provider-management, appointment, queue, message, and medical-record labels still contain English literals. Expand the translation audit before describing the full application as localized.
