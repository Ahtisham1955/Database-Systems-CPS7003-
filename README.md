# Riverside Medical Centre

CPS7003 Database Systems, Assessment 2: Database Driven Application.
A multi-tier clinic administration application built with Python, Flask and SQLite.
It uses **synthetic data only**; no real patient information is stored.

## Technology
- **SQLite** (Python standard-library `sqlite3`): relational storage, constraints, indexes.
- **Python data access layer** (`app/repositories/`): parameterised SQL, transactions, error mapping.
  SQLAlchemy is not used; the brief allows "Python and/or SQLAlchemy".
- **Flask + Werkzeug**: web entry point, sessions, password hashing.
- **HTML + Tailwind CSS**: presentation layer (compiled CSS is already included).
- **unittest** (standard library): automated test suite in `tests/`.
- **Git**: incremental development history.

## Architecture
Presentation (`app/web.py`, `app/ui.py`, `app/templates/`)
-> Business logic (`app/services/`: validation, booking rules, permissions)
-> Data access (`app/repositories/`: all SQL)
-> Database (`app/schema.sql`, `app/security-schema.sql`, SQLite file in `instance/`).

## Quick start (Windows PowerShell, from this folder)
Requires Python 3.11+ (developed on 3.13).

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/init_db.py
.\.venv\Scripts\python.exe scripts/seed_db.py
.\.venv\Scripts\python.exe scripts/setup_security.py
.\.venv\Scripts\python.exe scripts/optimise_db.py
.\.venv\Scripts\python.exe scripts/create_user.py clinic_admin --role admin
.\.venv\Scripts\python.exe run.py
```
Then open http://127.0.0.1:5000/login and sign in with the account you just created.
`create_user.py` asks for a password (12-128 characters) at a hidden prompt; no default
passwords exist. More accounts (receptionist, clinician) are described in
[login and security](docs/login-security.md). On macOS/Linux use `.venv/bin/python`.

`init_db.py` refuses to overwrite an existing database. To start again, delete
`instance/riverside.sqlite3` first, or pass `--database instance/other.sqlite3`
to every setup script.

## Run the tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Tests create their own temporary databases and do not touch `instance/`.

## Command-line demonstrations
| Script | Shows |
| --- | --- |
| `scripts/show_appointments.py` | Multi-table JOIN over appointments |
| `scripts/demo_crud.py` | CRUD through the data access layer (disposable DB) |
| `scripts/demo_booking.py` | Booking rules, overlaps, cancellation (disposable DB) |
| `scripts/demo_reports.py` | Aggregate / GROUP BY / HAVING report queries |
| `scripts/benchmark_database.py` | Index benchmark with query plans |

Standalone SQL for the reports is in `queries/`.

## Folder structure
- `app/` - application code (templates, static CSS, services, repositories, schema SQL)
- `scripts/` - setup, provisioning, demo and benchmark scripts
- `tests/` - unittest suite
- `queries/` - report SQL
- `docs/` - requirements, design, ER diagram and development notes
- `evidence/` - captured test output, query results and benchmark data
- `instance/` - local runtime database and session secret (not committed)

## Documentation
- [Requirements and assumptions](docs/requirements.md)
- [Database design and ER diagram](docs/database-design.md) ([Mermaid source](docs/er-diagram.mmd), rendered `docs/er-diagram.png`)
- [SQLite implementation](docs/sqlite-implementation.md), [sample data](docs/sample-data.md)
- [Data access layer](docs/data-access-layer.md), [appointment booking](docs/appointment-booking.md)
- [Login and security](docs/login-security.md), [screens](docs/html-tailwind-screens.md), [role dashboards](docs/role-dashboards.md)
- [Reporting](docs/reporting.md), [performance and testing](docs/performance-and-testing.md)
- [Final verification](evidence/final-verification.md)

## Rebuilding CSS (optional)
Only needed if templates change: `npm ci` then `npm run build:css` (Node.js required).

## Notes
- Dates use ISO `YYYY-MM-DD`; timestamps `YYYY-MM-DD HH:MM:SS` (UTC).
- `run.py` is a local development server bound to 127.0.0.1 without debug mode.
  Production use would need `APP_ENV=production`, a `SECRET_KEY`, HTTPS and a WSGI server.
