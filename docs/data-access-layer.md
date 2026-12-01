# Data access layer - core CRUD

## Implemented scope
app/repositories/records.py owns SQL operations for patients, professionals and services.
Each concrete repository exposes create, get, list_all, update and delete. Returned
records are plain dictionaries. get returns None for an absent ID; update/delete
raise RecordNotFound. list_all orders by ID and supports validated limit/offset.
The appointment summary now runs through AppointmentRepository rather than SQL
inside the command-line presentation script.

This dedicated Python data access layer meets the brief's Python and/or SQLAlchemy
choice. SQLAlchemy is not installed or required for this step; any later ORM
adoption must preserve schema and tests. No Flask or Tailwind interface yet.

## Responsibility boundaries
- Repository: parameterised SQL, field allowlists, transaction/connection lifetime,
  database error translation and persistence.
- Future services: calendar/contact validation, permissions, eligibility,
  scheduling transactions and allowed status changes.
- Future presentation: forms and user-facing messages.

Every operation closes its connection. Writes commit on success and roll back on
failure. Each operation is one transaction; operations spanning multiple entities
will require a shared service-owned transaction, not chained independent commits.
Foreign-key enforcement is enabled per connection by the existing helper.

All values use SQL parameters. Table/column names come from fixed class definitions
and field allowlists; IDs must be positive integers (booleans are rejected).
Clients cannot set record IDs or update a patient's registration timestamp.
DataIntegrityError wraps SQLite constraint failures; DatabaseOperationError wraps
other SQLite failures. Original exceptions remain available as __cause__ for
internal diagnostics, not direct exposure to end users.

Physical deletion is for unreferenced eligible records; database foreign keys
block deletion of referenced records. update(id,is_active=0) supports deactivation.
Permission to do either operation will be enforced in the service layer.
Appointment writes, account management and appointment outcome writes are deferred
to the booking/security service step so they can enforce the documented rules.
No claim is made that full assessment functionality is complete.

## Executable demonstration
```powershell
python scripts/demo_crud.py
python scripts/show_appointments.py
python -m unittest discover -s tests -v
```
The CRUD demo creates a disposable database and performs all four operations for
all three entities. It does not modify the seeded project database.
See evidence/data-access-results.md for observed checks.
