# Database design - Riverside Medical Centre

Schema version 1 is implemented in app/schema.sql. Database constraints and appointment business rules are implemented; 38 automated tests pass. Login/session authentication and broader permissions integration remain planned. See appointment-booking.md. Based on the supplied CPS7003 brief and requirements.md. Use synthetic data only.

## Field conventions
All fields are required (NOT NULL) unless marked optional in the diagram. Every id is INTEGER PRIMARY KEY. Dates are ISO YYYY-MM-DD; timestamps are consistently formatted YYYY-MM-DD HH:MM:SS stored as TEXT. Scheduling now consistently uses UTC (see appointment-booking.md). No multi-site/timezone conversion functionality is claimed.

All is_active fields are INTEGER, default 1, CHECK(is_active IN (0,1)). Names, usernames, phone and outcome must be trimmed and non-empty. Application validation checks calendar validity, email format when supplied and birth dates not in the future. Phone is TEXT to retain leading zeros. Patient names/contact details are not unique: people can share them.

## Exact keys and constraints
- patients: fields shown below; email optional. registered_at records registration timestamp.
- professionals: role is a professional role (doctor/nurse), different from account role. specialism is an optional single primary specialism; multiple specialisms are a future extension.
- services: name UNIQUE COLLATE NOCASE; duration_minutes INTEGER with CHECK(duration_minutes > 0); description optional.
- professional_services: composite PRIMARY KEY(professional_id, service_id); each member is an FK to its named parent table. This resolves the many-to-many relationship. Keep used pairs, deactivating them instead of deleting history.
- users: username UNIQUE COLLATE NOCASE; password_hash stores a securely generated hash, never plaintext. role CHECK IN ('admin','receptionist','clinician'). professional_id optional UNIQUE FK to professionals.id. CHECK(role != 'clinician' OR professional_id IS NOT NULL). Professionals have zero/one account; clinician accounts must link to a professional. No patient login/public registration.
- appointments: patient_id FK to patients.id; (professional_id,service_id) is a composite FK to professional_services. created_by_user_id FK to users.id, taken from the authenticated session. CHECK(ends_at > starts_at); status CHECK IN ('booked','completed','cancelled'), default booked. Validate canonical timestamps before comparing/storing them.
- appointment_records: appointment_id UNIQUE FK to appointments.id. recorded_by_user_id FK to users.id, taken from the authenticated session. follow_up_date optional valid date on/after the appointment date; administrative_notes optional. outcome required.
- All FKs use ON DELETE RESTRICT and ON UPDATE RESTRICT. Enable PRAGMA foreign_keys=ON on every SQLite connection. Application maintains created_at and updated_at; column names alone do not update timestamps.

## Cardinalities
| Parent | Child | Rule |
| --- | --- | --- |
| patients | appointments | Patient has zero/many appointments; appointment has exactly one patient. |
| professionals | professional_services | Professional has zero/many pairings; pairing has one professional. |
| services | professional_services | Service has zero/many pairings; pairing has one service. |
| professional_services | appointments | Pairing has zero/many appointments; appointment uses exactly one pairing. |
| professionals | users | Optional one-to-one; clinician account linkage is mandatory. |
| users | appointments | User creates zero/many appointments; each has one creator. |
| appointments | appointment_records | Appointment has zero/one outcome record; record belongs to one appointment. |
| users | appointment_records | User authors zero/many records; each has one author. |

The composite pairing relationship also ensures each appointment has one professional and service; redundant direct edges are omitted from the diagram.

## Business rules (our documented assumptions)
1. New bookings require active patient, professional, service and professional/service pairing.
2. At booking calculate ends_at from starts_at plus the service's current duration. Store both timestamps so later service-duration edits do not change historical bookings.
3. Prevent overlapping non-cancelled appointments for both patient and professional. Overlap: existing.starts_at < proposed.ends_at AND existing.ends_at > proposed.starts_at. Back-to-back bookings are allowed; rescheduling excludes its own appointment ID.
4. Execute availability check and write in one SQLite write transaction, acquiring the write lock before the check (e.g. BEGIN IMMEDIATE). Handle busy/locked errors and verify concurrent booking behaviour during implementation.
5. Allow booked -> completed or booked -> cancelled; completed/cancelled are terminal. Only booked appointments may be rescheduled. Recalculate duration and recheck availability on rescheduling.
6. Complete an appointment and create its outcome record in one transaction. Completed appointments require exactly one record; booked/cancelled appointments have none. UNIQUE enforces the upper limit, while business logic enforces status consistency and required creation.
7. Cancel rather than delete appointment history. Deactivate referenced patients, staff, services and users. Physical deletion is only for unreferenced eligible records. Deactivation does not silently cancel existing bookings; surface them for review.
8. This is an administrative prototype, not prescribing or diagnostic software. Author fields retain original authorship, not a complete edit audit trail; full audit logging/versioning are future improvements.

## Proposed backend permissions
| Action | Admin | Receptionist | Clinician |
| --- | --- | --- | --- |
| Manage users/staff/services | Yes | No | No |
| Manage patient demographics | Yes | Yes | Read for own appointments |
| Book/reschedule/cancel | Yes | Yes | No |
| View schedules | All | All | Own only |
| Complete and manage outcome/notes | No | No | Own only |
| Administrative aggregates | Yes | Yes | Own schedule only |

One role per account. Enforce permissions in backend services, not only by hiding buttons. Clinician ownership follows users.professional_id. Security implementation choices will be explained before implementation.

## Normalisation rationale
- 1NF: one value per field; no comma-separated service lists.
- 2NF: professional_services.is_active depends on the complete composite key; other tables have single-column primary keys.
- 3NF: patient contacts, professional details and service defaults remain in their own tables. Appointments reference those records. Do not store derived patient age or aggregate counts. Stored start/end timestamps describe the booked interval, independent of later service defaults.

## Worked synthetic example
Patient 1 is Ali, professional 10 is Dr Sara, service 2 is General Check-up (20 minutes). Active pairing (10,2) exists. Receptionist user 5 creates appointment 101: patient_id=1, professional_id=10, service_id=2, starts_at='2026-12-08 10:00:00', ends_at='2026-12-08 10:20:00', status='booked', created_by_user_id=5. A second booking for Dr Sara at 10:10 overlaps; one at 10:20 does not. Dr Sara's linked clinician account completes it and creates its outcome record in one transaction.

## Performance and later verification
Candidate indexes include appointments(professional_id,starts_at), appointments(patient_id,starts_at), appointments(service_id), appointments(created_by_user_id), appointment_records(recorded_by_user_id) and professional_services(service_id). PK/UNIQUE already provide unique indexes. Measure representative queries with EXPLAIN QUERY PLAN and timings before claiming optimisation.

Check constraints, valid/invalid operations, transactions, permissions and concurrent overlaps during implementation. This document specifies intended behaviour, not executed test results.

## ER diagram

```mermaid
erDiagram
 patients ||--o{ appointments : books
 professionals ||--o{ professional_services : offers
 services ||--o{ professional_services : available_for
 professional_services ||--o{ appointments : permits
 professionals o|--o| users : linked_account
 users ||--o{ appointments : creates
 appointments ||--o| appointment_records : has
 users ||--o{ appointment_records : writes
 patients {
  INTEGER id PK
  TEXT first_name
  TEXT last_name
  TEXT date_of_birth
  TEXT phone
  TEXT email "optional"
  TEXT registered_at
  INTEGER is_active
 }
 professionals {
  INTEGER id PK
  TEXT first_name
  TEXT last_name
  TEXT role
  TEXT specialism "optional"
  INTEGER is_active
 }
 services {
  INTEGER id PK
  TEXT name UK
  TEXT description "optional"
  INTEGER duration_minutes
  INTEGER is_active
 }
 professional_services {
  INTEGER professional_id PK,FK
  INTEGER service_id PK,FK
  INTEGER is_active
 }
 users {
  INTEGER id PK
  TEXT username UK
  TEXT password_hash
  TEXT role
  INTEGER professional_id FK,UK "optional"
  INTEGER is_active
 }
 appointments {
  INTEGER id PK
  INTEGER patient_id FK
  INTEGER professional_id FK "composite FK member"
  INTEGER service_id FK "composite FK member"
  TEXT starts_at
  TEXT ends_at
  TEXT status
  INTEGER created_by_user_id FK
  TEXT created_at
  TEXT updated_at
 }
 appointment_records {
  INTEGER id PK
  INTEGER appointment_id FK,UK
  TEXT outcome
  TEXT administrative_notes "optional"
  TEXT follow_up_date "optional"
  INTEGER recorded_by_user_id FK
  TEXT created_at
  TEXT updated_at
 }
 users ||--o{ auth_sessions : has
 auth_sessions {
  TEXT token_hash PK
  INTEGER user_id FK
  INTEGER expires_at
 }
 login_attempts {
  TEXT attempt_key PK
  INTEGER failures
  INTEGER window_started
 }
```

Security schema version 2 adds auth_sessions and login_attempts. See login-security.md for fields, retention behaviour and exception to history deletion rules. Login attempts have no FK: unknown usernames must also be throttled.
