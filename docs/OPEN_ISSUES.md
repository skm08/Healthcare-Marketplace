# Open issues and launch blockers

This list is maintained during implementation. A file or route existing is not evidence of complete behavior.

## Verified fixes

- Provider self-edit and administrative verification updates use row locks and narrow updates; MySQL regressions verify identity edits reset approval and concurrent profile fields are preserved.
- Appointment expiry and terminal appointment/diagnostic transitions synchronize existing queue entries. Direct diagnostic check-in creates the queue entry, and doctor active capacity is shared across chambers on a date. Focused MySQL regressions cover these paths.
- Clinical record creation, audit insertion, provider approval re-check, correction revision, and audit are now inside transactions. MySQL API tests cover rollback, record ownership, revision preservation, and private reads.
- Messaging now exposes `unread_count`, uses monotonic message-ID read cursors, retains later messages as unread, and returns authorized image URLs. MySQL API tests cover cursor behavior and nonparticipant denial.
- Backend API coverage includes appointment and diagnostic booking flows, queue operations, messaging membership/cursors, clinical access/revisions, credential downloads, posts/reviews, and sponsored ad filtering. The full backend suite passes at 88%; some view/admin branches and all scenarios A–F still need broader tests.
- Browser E2E passes five tests covering patient authentication/profile/password recovery, Bangla auth, portions of scenarios A and B (booking request and provider confirmation), future-date action visibility, and the patient-doctor text exchange/unread flow (partial C). Check-in, service completion, records, reviews, provider-pair messaging, content, and security scenarios remain to be exercised as full browser journeys.
- Full localization and all management workflows have not been audited for completeness.

## Remaining implementation gaps

- Public profile-image moderation/approval is not implemented; uploaded profile images become public immediately. Legal retention configuration exists but no deletion/retention operations workflow is implemented.

## Verification still in progress

- Complete backend/frontend integration and compare UI payloads with API_CONTRACT.md.
- Extend Playwright through the remaining lifecycle steps in scenarios A and B, then cover C–F and additional high-risk authorization branches.
- Audit localization-sensitive workflows, dashboards, and management surfaces against the full specification.
- Keep coverage at or above 85% as branches/features change; latest measured aggregate is 88%.

## Deployment-specific requirements

- Real domain/DNS, successful TLS issuance, deliverable SMTP, and recovery/email-verification workflows.
- Host/storage encryption, independent malware scanning/quarantine where applicable, access monitoring, and disk/certificate/backup alerts.
- Administrative MFA or a protected upstream administration gateway; staff least-privilege provisioning and access review.
- Immutable release-image digests, vulnerability scans, capacity/load testing, and a release/rollback process.
- Encrypted off-host backups and a timed isolated restore drill. Included scripts have not established an actual production recovery objective.
- Independent application security assessment; healthcare privacy review; trained professional-verification and moderation operations.
- Qualified Bangladesh legal/regulatory review of consent, terms, privacy notices, retention, patient access/correction/deletion, children, advertising, and incident response.

## Deliberate initial limitations

- SPA discovery rendering has SEO limitations; see ARCHITECTURE.md for a public-route prerendering upgrade path.
- Polling replaces WebSockets. Queue wait/report turnaround values are estimates, never guarantees.
- No automatic BMDC lookup. No native mobile apps, payment gateway, fees/subscriptions, video/audio posts, telemedicine, report-file delivery, or AI clinical advice.
- Private storage is on a single host initially. Named volumes do not provide off-host resilience or encryption themselves.
- Credential uploads initially accept sanitized JPEG/PNG/WebP images. PDF and general document uploads require a separately operated quarantine/scanning workflow and are not supported.
- Newly submitted community posts require moderator approval before public publication. Clinical records and private conversations are deliberately absent from ordinary Django Admin browsing.
- Docker base image tags are patch-following tags; use approved digests for a release requiring bit-for-bit reproducibility.
