# Synthetic seed data and JOIN walkthrough

## Run from the project folder
```powershell
python scripts/seed_db.py
python scripts/show_appointments.py
python -m unittest discover -s tests -v
```
An existing schema-v1 or security-v2 database is required. Optional --database PATH is supported
by both commands. No third-party packages are required at this stage.

## Fixtures
18 rows: 3 patients, 2 professionals, 2 services, 3 professional/service pairings,
4 inactive demo accounts, 3 appointments and 1 appointment outcome.
All records are fictional. Contact strings are explicit DEMO values and email
addresses use example.invalid. These are database learning fixtures, not a
finished form-validation demonstration. Demo accounts contain unusable password
sentinels, are inactive and cannot log in. They represent historical authorship;
activate real development accounts only through the later security setup.

The conceptual design example used service ID 2 for General Check-up; this
concrete fixture set uses ID 1. IDs are internal references, not fixed business
identifiers. Every appointment points to its correct offered service pairing.
Sana's registration predates her completed visit; follow-up is after the visit.

## Repeat runs and conflicts
The loader opens one BEGIN IMMEDIATE transaction, verifies supported schema version 1 or 2,
and inserts records in parent-before-child order. Matching fixture rows are
unchanged. If an ID matches different content or a unique name conflicts, it
aborts and rolls back all inserts from that run. It never replaces user edits.
This is deliberately conservative: after editing fixtures through the app,
use a separate fresh demo database instead of expecting seeding to reset it.
All SQL values are parameterised. Table/column identifiers come only from
static source definitions, not user input.

## How the JOIN works
See queries/appointment_summary.sql for the exact executable query.
- appointments AS a is the starting table.
- JOIN patients p ON p.id = a.patient_id replaces the patient reference with readable patient details.
- JOIN professionals hp ON hp.id = a.professional_id finds the assigned professional.
- JOIN services s ON s.id = a.service_id finds the service name.
- LEFT JOIN appointment_records keeps appointments even when no outcome exists.
- COALESCE displays No outcome recorded for a missing outcome.
- ORDER BY sorts by start timestamp, then appointment ID.

Appointment 101 stores patient_id=1, professional_id=10 and service_id=1.
The query looks up Ali Example, Sara Example and General Check-up. It does not
copy those names into the appointment table. The professional role is stored
separately, so the result does not automatically add a Dr prefix.

## Observed verification
On 2 December 2026 the first local seed inserted 18 rows; the repeat inserted 0
and left 18 unchanged. The JOIN returned 3 rows in chronological order: completed
102, booked 101, cancelled 103. Only completed 102 has an outcome.
Database integrity check returned ok and foreign key check found no violations.
All 18 tests passed: 13 schema tests plus 5 seed/JOIN tests. New tests cover
repeatability, actual JOIN output, conflict rollback, changed-row protection and
wrong-version refusal. See evidence/seed-test-output.txt and
 evidence/appointment-join-result.txt for actual captured output.

Scheduling validation, permissions, login and application CRUD remain future work.
