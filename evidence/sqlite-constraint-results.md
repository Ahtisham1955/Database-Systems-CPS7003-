# SQLite constraint verification

Actual execution on 2 December 2026 using Python 3.13 and standard-library unittest/sqlite3.
Command: python -m unittest discover -s tests -v
Result: Ran 13 tests in 0.252s; OK. All 13 passed.

| Case / input | Expected | Actual |
| --- | --- | --- |
| Open schema and a fresh connection | Seven tables, version 1, FK enabled | Passed |
| Valid synthetic linked appointment and outcome; reopen connection | JOIN returns Ali / Check-up / Completed; integrity ok | Passed |
| Appointment with patient 999 | Reject missing FK | IntegrityError, passed |
| Existing service without professional pairing | Reject composite FK | IntegrityError, passed |
| RECEPTION and CHECK-UP duplicate names | Reject case-insensitive duplicates | IntegrityError, passed |
| Durations 0, -10, 1.5; active flag 2 | Reject invalid values | IntegrityError, passed |
| Unlinked clinician, unknown role, duplicate professional link | Reject | IntegrityError, passed |
| End equals start; unknown appointment status | Reject | IntegrityError, passed |
| Delete referenced patient; change referenced professional ID | Restrict | IntegrityError, passed |
| Second outcome for one appointment | Reject | IntegrityError, passed |
| Blank patient first name, NULL phone, duplicate service pairing | Reject | IntegrityError, passed |
| Initialise same file again | Refuse without changing bytes or patient record | FileExistsError, unchanged, passed |
| Connect to missing file | Refuse rather than create blank database | OperationalError, no file, passed |

Project database was then created with python scripts/init_db.py.
Inspection found seven tables, each with zero records; user_version=1,
foreign_keys=1, integrity_check=ok and zero foreign_key_check violations.
Git check-ignore confirmed instance/riverside.sqlite3 is excluded.

These are database-constraint tests, not UI, authentication, scheduling or
performance tests. Synthetic fixture data remains in disposable test databases.
