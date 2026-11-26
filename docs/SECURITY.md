# Security and healthcare privacy

## Implemented controls and trust model

Django session cookies are HttpOnly and secure in production, with SameSite=Lax and CSRF enforcement on unsafe requests. Login protection uses database-backed django-axes; DRF throttles are additional abuse controls, not a substitute for brute-force protection. Public registration cannot assign staff, superuser, or professional verification. Use a private administrative network/access gateway and MFA before real deployment; native administrator MFA is not provided by this repository.

The backend enforces object ownership, role boundaries, completed-visit eligibility, provider verification, conversation membership, and lifecycle transitions. The frontend is not a security boundary. Ordinary staff must not have blanket access to clinical records or conversation contents. Grant specific verification/moderation permissions rather than broad superuser access. Keep superuser access exceptional and audited operationally.

Public media and private credentials have separate storage roots and Docker volumes. Caddy receives no private volume. Credential files are delivered only through authorized Django endpoints. Image validation must inspect bytes and re-encode accepted images rather than trusting extensions or MIME headers. Size limits apply at the proxy and application. No report-file delivery or general-purpose message attachment feature is introduced.

The production proxy adds HSTS, content-type sniffing protection, a restrictive SPA Content Security Policy, referrer policy, and denied camera/microphone permissions. The application uses ORM parameterization and text rendering rather than interpreting user HTML. Request logging must exclude bodies, clinical text, passwords, and recovery-token query strings.

Django Admin uses Django Unfold with least-privilege staff groups. Provider decisions use the existing row-locking admin workflow and metadata audit event. Booking and queue pages are read-only; moderation updates only existing status fields and audit metadata. Account status changes are limited to non-staff marketplace accounts and require a confirmation screen. General admins cannot browse medical records, message bodies, or conversation-linked report text. Conversations expose participant IDs and activity metadata only. Credential downloads continue through the existing authorized API endpoint. See [ADMIN_PANEL.md](ADMIN_PANEL.md) for the exact staff permission map.

## Required launch controls

- Independently assess authentication, CSRF, object access, uploads, clinical audit trails, and concurrent transaction behavior against the exact release.
- Configure SMTP and verify recovery/email-verification delivery and expiry. Confirm production email verification policy and recovery support procedures.
- Restrict Django Admin using an upstream identity-aware gateway/VPN and MFA; document emergency access and revoke dormant accounts.
- Enable host/disk/storage encryption; Docker volumes alone do not encrypt data. Use TLS for any off-host database/storage transport.
- Configure malware scanning and quarantine if credential document formats beyond safely decoded images are accepted. No malware-scanner service is bundled; do not advertise uploads as scanned.
- Monitor authentication abuse, provider verification changes, expiry failures, stale queues, disk space, backup outcomes, and certificate renewals without collecting medical contents.
- Establish incident response, professional identity verification, moderation, patient correction, and account recovery procedures with trained owners.
- Review application/container dependencies and pin tested release image digests; CI existence is not a vulnerability scan or penetration test.

## Clinical data

Clinical records are clinician-authored only after eligible completed visits. Patient ownership grants read access; it does not grant editing of clinician findings. Author access is limited to their own authorized records; unrelated clinicians and diagnostic centers cannot inspect them. Corrections retain prior versions and sensitive reads/changes produce metadata-only audit events. Retention is configurable, but a configured number is not a legal determination and no automatic deletion policy should be activated without approval.

Account deactivation must preserve legally required clinical and booking history. Do not casually cascade-delete patient accounts or hard-delete clinical records. Requests for deletion/export/correction require identity verification, authorized review, minimal disclosure, and an auditable decision. Do not place diagnoses, prescriptions, message text, or individual booking activity into advertising systems or analytics.

## Bangladesh review

This repository does not claim automatic compliance with Bangladesh law. Qualified Bangladesh legal, healthcare, privacy, and professional-regulatory reviewers must approve the operating entity's obligations, consent and notice language, provider verification process, professional-advice boundaries, retention periods, correction/access/deletion procedures, children's data policy, data residency/cross-border handling, breach notifications, advertising rules, and processor/vendor arrangements. Privacy and terms pages are clearly marked draft legal placeholders until replaced with approved text.

Messaging is coordination, not an emergency response service. Waiting times and diagnostic turnaround are estimates. Public education is not personalized clinical advice. Document verification is manual; no official BMDC API integration is assumed.

## Reporting

Do not post vulnerability proofs containing patient data in public issues. The deployment operator must publish a monitored security contact and responsible disclosure process before launch. Synthetic demonstrations and automated tests must never use real patient records.
