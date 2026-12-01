# SQLite implementation - schema version 1

## How it works
1. app/schema.sql defines seven tables, required fields, keys and CHECK constraints.
2. app/database.py opens existing databases with foreign keys enabled on every connection.
3. scripts/init_db.py exclusively creates a new file and applies schema SQL within a transaction.
   An existing file is never overwritten. Failed creation cleans up only the newly created file.
4. PRAGMA user_version records schema version 1. Future schema changes will need a migration plan.

Schema initialisation creates seven empty tables. The subsequent seed step now adds
18 synthetic records to the local database; see sample-data.md. Test fixtures remain
isolated in temporary databases and are removed when tests finish. There are no
working login accounts yet; test hash sentinels are not authentication credentials.

## What the database enforces now
- Primary keys, required fields and non-empty mandatory names/phone/outcome/hash.
- Case-insensitive unique usernames and service names.
- Positive integer service duration; boolean active flags.
- Valid account roles and required professional link for clinicians.
- Unique professional/service pairings and composite appointment foreign key.
- Existing patient, appointment author and outcome author references.
- End time greater than start time for canonically formatted timestamps.
- Allowed appointment statuses and maximum one outcome per appointment.
- Restricted deletion/update of referenced parent keys.

## What is still planned
- Valid calendar dates, contact validation, whitespace normalisation and consistent timezone configuration.
- CRUD, active-record eligibility, permission enforcement and password hashing/login.
- Appointment overlap prevention and concurrency-safe booking transactions.
- Allowed status transitions and atomic appointment completion with its outcome record.
- Follow-up date compared against appointment date.
- SQLAlchemy integration and measured indexing/performance work. Synthetic seeding is now implemented separately.

A passing database test does not imply these business-layer rules are implemented.
Keep this SQL schema authoritative while introducing SQLAlchemy models; verify that
the mappings match it instead of silently creating a competing schema.

## Verification
Run python -m unittest discover -s tests -v. Tests create isolated temporary files.
See evidence/sqlite-constraint-results.md for the observed results.
