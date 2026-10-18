# Database and integrity

MySQL 8.4 is the primary supported database. Development and CI use the same engine family. SQLite fallback checks cannot establish MySQL transaction correctness.

## Main relationships

- A custom account has exactly one marketplace role; provider/patient profile data relates to that identity.
- A doctor has experience entries, private credentials, chambers, recurring schedules, and date exceptions.
- A chamber belongs to a doctor. An appointment links patient, doctor/chamber, start/end time, lifecycle status, and historical fee details.
- A diagnostic center owns test listings. A booking links one patient to one test and snapshots price/turnaround at request time.
- Date/session queues own unique serial entries linked to a booking or a minimal walk-in description. Queue entries are not clinical-record access grants.
- A two-member conversation contains ordered messages and read state. Role pairs are constrained by the service.
- A medical record links one completed appointment and its author/patient. Corrections preserve historical revisions. Audit records contain event/actor/object metadata, never clinical text.
- A review links one completed appointment. Public posts and doctor-only social interactions remain separate from private clinical data.
- Advertisements have placement and active date boundaries; there is no clinical targeting table.

The migrations and `backend/apps/marketplace/models.py` are the field-level source of truth. Do not edit applied migrations to rewrite clinical history. Use new migrations and test them on a restored staging copy.

## Transaction rules

Lock a stable parent row before testing doctor-time overlap and creating an appointment. Every booking/cancellation/expiration path must follow the same lock order; locking only matching appointments is insufficient when the result set is empty. Do not use PostgreSQL partial unique indexes to enforce active reservations on MySQL. Historical cancelled/rejected rows remain retained while active reservations are released by the central transition service.

Queue allocation locks its queue parent, increments/allocates the serial under the transaction, and enforces a unique queue/serial constraint. Queue/service transitions must be validated under lock. Deadlock retries must replay an entire transaction, be bounded, and never retry arbitrary validation errors. IntegrityError is not successful booking.

Price values use decimal arithmetic; never accept frontend-calculated fees as authoritative. Diagnostic bookings preserve booking-time price and estimated report delivery separately from queue waiting time. User-facing dashboard totals are database aggregates over actual completed records.

## Time and indexes

UTC-aware timestamps are persisted and displayed in Asia/Dhaka. Recurring weekly times and appointment slots are interpreted in the configured local zone. Index ownership, status, date, and conversation ordering filters. Foreign keys use deliberate protection or cascading only where history permits it. Application validation complements database constraints; neither frontend validation nor a status string alone enforces integrity.

Use `python manage.py makemigrations --check --dry-run` in CI and apply `python manage.py migrate --noinput` explicitly in production. Back up first, evaluate locking/time costs on realistic data, and plan code/schema rollback compatibility.
