# Riverside Medical Centre

CPS7003 - Database Driven Application. Deadline: 11 December 2026.

A clinic administration application using synthetic data only.

## Proposed technology
- Python and Flask: application requests and behaviour.
- SQLite: relational storage (required by the brief, along with Python).
- SQLAlchemy: database models and access.
- HTML and Tailwind CSS: interface structure and styling.
- pytest: relevant automated checks as features are implemented.
- Git and private GitHub repository: genuine incremental development history.

## Current status
Core CRUD, booking rules and login/security are implemented. The security upgrade
adds two tables to the seven clinic tables (schema version 2). Responsive HTML/Tailwind screens and protected booking endpoints are available.
The Reports screen now adds six administrative queries; see docs/reporting.md and captured test output for current verification.
See [login setup and security](docs/login-security.md) for virtual-environment,
installation, migration and local account-creation commands.

The dedicated data access layer uses Python sqlite3; tests use unittest. Flask and
Werkzeug implement the web/security entry point. No ORM/test-framework replacement
is needed to meet the brief's Python and/or SQLAlchemy requirement.

## Create the local database
From this project folder, with Python 3 installed:

```powershell
python scripts/init_db.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The database is instance/riverside.sqlite3 and is excluded from Git. If that file
already exists the initialiser exits with a clear message and leaves it untouched.
It does not migrate existing schemas. For a separate disposable database use:

```powershell
python scripts/init_db.py --database instance/practice.sqlite3
```

Dates use ISO YYYY-MM-DD, and timestamps use YYYY-MM-DD HH:MM:SS.
Full calendar/input validation, scheduling transactions and access control belong
to later phases. See [implementation notes](docs/sqlite-implementation.md) and
[actual constraint-test results](evidence/sqlite-constraint-results.md).

## Structure
- app/templates/: HTML pages.
- app/static/: CSS and other static assets.
- app/services/: business rules and validation.
- app/repositories/: database operations.
- app/models/: SQLAlchemy database models.
- docs/: requirements, design and development notes.
- evidence/: actual screenshots, query results and test evidence.
- instance/: local runtime database, excluded from Git.

Architecture: presentation -> business logic -> data access -> SQLite storage.

## Learning workflow
Explain each step, implement it, verify it and explain the result. Make meaningful commits during development. Never fabricate screenshots, test results or commit history.

See docs/requirements.md for scope and assessment coverage.

## Submission
Maximum 3,000-word report PDF, submitted separately from the software ZIP. The ZIP must contain relevant files and verified run instructions. Keep the repository private in line with the brief's sharing restriction.

## Database design
[Design and ER diagram](docs/database-design.md), with [editable Mermaid source](docs/er-diagram.mmd). Schema version 1 and synthetic seeding implemented; core entity CRUD data access is implemented. The foundation commit has been pushed to the private GitHub repository.

## Synthetic data and JOIN demo
See [sample data walkthrough](docs/sample-data.md). After creating the database, run:

```powershell
python scripts/seed_db.py
python scripts/show_appointments.py
```

The loader inserts 18 fictional records and refuses conflicting edits. Repeating it against unchanged fixtures creates no duplicates. Demo accounts are inactive.

## Data access layer
See [repository implementation](docs/data-access-layer.md) and [verification evidence](evidence/data-access-results.md). Run `python scripts/demo_crud.py` for patient, professional and service CRUD in a disposable database. Appointment lifecycle writes now use the booking business service.

## Appointment booking rules
See [booking implementation](docs/appointment-booking.md) and [test evidence](evidence/booking-test-results.md). Run `python scripts/demo_booking.py` for a disposable workflow demonstration. All appointment timestamps use UTC; active account roles are checked, but login/session authentication is still future work.

## Login/security setup
Follow [security instructions](docs/login-security.md). Existing local database is migrated; create your own staff password with the interactive local CLI before signing in. No default credentials are provided.

## HTML and Tailwind screens
See [screen implementation](docs/html-tailwind-screens.md). Compiled local CSS is included; run `npm.cmd ci` and `npm.cmd run build:css` only when rebuilding styles.

## Administrative reports
Active admins/receptionists can open Reports for date-filtered service activity, staff workload, cancellations, patient activity and follow-up review. See [definitions and evidence](docs/reporting.md). Run `python scripts/demo_reports.py` inside the project virtual environment for reproducible synthetic results.

Verification: 69 tests passed after the reporting step; actual output and expected/actual report checks are in [reporting verification](evidence/reporting-verification.md). Remaining phases: measured performance/final testing, then report/submission packaging.

## Performance and final verification
Run `.\.venv\Scripts\python.exe scripts/optimise_db.py` once after database/security setup (repeat runs are safe). See [measured performance and final testing](docs/performance-and-testing.md) for actual timings, query plans, tradeoffs and verification scope. The HTML appointment list is paginated; dashboard reads are bounded.

Final acceptance: **87 tests passed** from a clean source copy using the pinned Python environment. See [final verification](evidence/final-verification.md) and [raw timing evidence](evidence/performance-benchmark.json). Local index installation preserved all records. Phase 9 (report/submission package) remains.

## Role-specific dashboards
Admin, reception and doctor now have separate root-page layouts, metrics and quick actions. Doctor queues and follow-ups are restricted by professional ID. See [dashboard behaviour](docs/role-dashboards.md) and [test output](evidence/dashboard-test-output.txt). Restart the Flask server after updating source.

Latest dashboard-update verification: **93 tests passed**. The live local app has been restarted; sign in with your existing account to see the appropriate dashboard.
