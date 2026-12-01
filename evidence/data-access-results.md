# Data access layer verification

Actual execution on 2 December 2026.
Command: python -m unittest discover -s tests -v
Observed: Ran 26 tests in 0.812s; OK (13 schema + 5 seed + 8 repository tests).

| Repository test | Input and expected result | Actual |
| --- | --- | --- |
| CRUD for three entities | Create/read/update/delete patients, professionals, services; reopen confirms persistence | Passed |
| Failed update and duplicate name | Negative duration and case-insensitive duplicate rejected; original duration remains 20 | Passed |
| Referenced patient | Delete patient 1 rejected; deactivation allowed and record retained | Passed |
| Field/ID allowlists | Protected IDs, malicious field names, empty update, missing create fields, immutable metadata and invalid IDs rejected | Passed |
| SQL value payload | SQL-looking patient name stored as text; patient table intact | Passed |
| Missing record/database | Missing update/delete raises RecordNotFound; absent database raises DatabaseOperationError | Passed |
| Pagination | Stable ID order and offsets; invalid limits/offsets rejected | Passed |
| Appointment summary | Repository returns 102,101,103 and correct patient/outcome | Passed |

Command: python scripts/demo_crud.py
Observed for PatientRepository, ProfessionalRepository and ServiceRepository:
CREATE id=1; READ returns created record; UPDATE changes requested fields;
DELETE leaves remaining=0 and get=None. Temporary database removed.
Patient phone changed DEMO-CRUD -> DEMO-UPDATED; professional specialism changed
NULL -> General Practice; service duration changed 20 -> 30.

Command: python scripts/show_appointments.py
Observed three unchanged seeded appointments in chronological order:
102 Sana Example / Omar Example / Routine Observations / completed;
101 Ali Example / Sara Example / General Check-up / booked;
103 Bilal Example / Sara Example / General Check-up / cancelled.

These checks verify repository functionality, not login, UI or scheduling rules.
