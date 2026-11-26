# Permission matrix

The database/API is authoritative. Every object endpoint must filter by ownership or verify access before serialization, including downloads and nested resources.

| Resource/action | Patient | Doctor | Diagnostic center | Internal administrator |
| --- | --- | --- | --- | --- |
| Own account/profile | Own only | Own only | Own only | Account management permission |
| Professional verification | No | Submit own credentials | Submit own credentials | Explicit verification permission |
| Private credentials | No | Own documents | Own documents | Authorized verification reviewer |
| Chambers and availability | Public published read | Own management | No | Restricted operational review |
| Appointment request | Own booking with approved active provider | Receive own requests | No | No automatic clinical access |
| Appointment transitions | Eligible own cancellation/check-in | Own service lifecycle | No | Explicit operational procedures |
| Test catalog | Published read | Published read | Own management | Moderation/verification permissions |
| Diagnostic booking | Own request/cancellation/check-in | No | Own service lifecycle | Restricted operational review |
| Queue details | Own serial/status; no other patient identity | Own queues | Own queues | Explicit operational procedures |
| Clinical record read | Own records | Own authored records | Never | Not ordinary staff access |
| Clinical record create/correct | Never | Eligible completed consultation; own authorship | Never | No clinical authorship privilege |
| Messages | Member; approved doctor/center inquiries | Member; approved provider pairs | Member; approved provider pairs | No blanket staff content browsing |
| Public posts | Own posts | Own posts | As limited by content policy | Explicit moderation permissions |
| Doctor-post interactions | Authenticated interactions | Authenticated interactions | Authenticated interactions | Moderation permissions |
| Reviews | One doctor review per own completed consultation; one center review per own completed diagnostic booking | Read approved reviews | Read approved reviews | Explicit review moderation |
| Advertisements | Public active placements | Public active placements | Public active placements | Advertisement management permission |

## Django Admin staff roles

The Unfold-themed `/admin/` interface retains server-side permission checks. Sidebar filters are convenience only; model admin permissions remain authoritative.

| Group | Grant |
| --- | --- |
| Provider Verification Staff | `marketplace.verify_provider`, view provider and credential metadata; downloads pass through the existing authorized private-file endpoint |
| Operations Staff | View users and suspend/reactivate non-staff accounts; read-only booking, test, queue, and conversation metadata |
| Content Moderator | Moderate public post/comment/review states and public-content reports |
| Advertisement Manager | Add/view/change advertisement campaigns; deletion is disabled |
| Security/Audit Reviewer | View audit metadata and non-content conversation/report metadata |
| Superuser | Django staff/group provisioning and full admin access; exceptional use only |

Run `python manage.py setup_admin_groups` after migrations to create/synchronize these named groups, then assign them using a superuser. The command does not grant `is_staff` or create accounts. No group receives clinical-record or message-body access. For full details see [ADMIN_PANEL.md](ADMIN_PANEL.md).

Exactly three public registration roles exist: patient, doctor, diagnostic center. Staff/superuser flags are internal Django privileges, not extra marketplace account types. Professional verification is distinct from email or phone verification. Entering a number does not verify ownership. Suspension prevents new public booking; historical records remain available to authorized owners according to retention policy.

Patients cannot review unrelated or incomplete visits. Review status is server/admin controlled; pending reviews are visible only to their author, while the public receives approved reviews for active, approved providers. Doctors cannot change another doctor's chambers, schedules, records, or bookings. Centers cannot change another center's catalog or bookings. Neither object IDs nor UI route visibility confer authorization. API errors must avoid returning private object contents when denying access.

See the final implementation checklist and tests for supported actions and remaining gaps. This matrix is the intended authorization contract; any untested or missing enforcement is a release blocker, not implied permission.
