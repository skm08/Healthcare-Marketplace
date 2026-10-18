# Instructions for AI coding agents

Before changing code, read [the project guide](docs/PROJECT_GUIDE.md), [implementation status](docs/IMPLEMENTATION_STATUS.md), [open issues](docs/OPEN_ISSUES.md), and the relevant detailed documents linked from the guide. Check `git status` and inspect the diff first. Preserve existing user changes and do not reset, clean, regenerate, or replace the repository.

Implement one vertical feature slice at a time: database model and migration, domain/service rules, serializer and authorization, API contract and tests, then frontend, types, and documentation. Keep permission enforcement in Django. Use transactions and MySQL row locks for booking, review eligibility, queue allocation, and other integrity-sensitive changes. Add a regression test for each security or state-transition rule.

Use Docker Compose and MySQL for development and backend verification. Run the focused test first, then relevant checks. Run full suites when the scope and available time support them. Report exact commands and actual pass/fail results; do not infer success from existing test files, CI configuration, or an earlier run. Update `docs/VERIFICATION.md`, `docs/IMPLEMENTATION_STATUS.md`, and `docs/OPEN_ISSUES.md` when evidence or known gaps change.

Never seed production, change account roles or verification through public input, expose private credentials/clinical data, or add payments, telemedicine, automated diagnosis, prescriptions, pharmacy ordering, or other deliberately excluded features without explicit product direction. Demo users, profiles, reviews, appointments, and credentials are fictional and development-only.

Do not claim legal, clinical, privacy, or production approval. Before handling real patient data, operational safeguards and Bangladesh legal/healthcare/privacy review remain necessary. See [security](docs/SECURITY.md) and [deployment](docs/DEPLOYMENT.md).
