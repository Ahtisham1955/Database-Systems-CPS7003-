# Appointment booking rules and validation

## Implemented boundaries
app/services/booking.py contains rules and validation; app/repositories/booking.py
contains parameterised SQL. The service uses a shared transaction for each workflow.
BookingService exposes book, reschedule, cancel and complete. No UI or login exists yet.
actor_id must later come from the authenticated server session, never a request field;
current service role checks do not themselves authenticate callers.

## Scheduling convention and assumptions
This single-site prototype now explicitly uses UTC. Stored strings are canonical
YYYY-MM-DD HH:MM:SS in UTC, and the system clock is UTC. Existing synthetic timestamps
are interpreted as UTC. This refines the earlier pending clinic-timezone decision.
Future screens must label UTC clearly; no browser-local conversion is implemented.
These rules are scenario design choices, not exact rules quoted from the teacher.

## Enforced behaviour
- Active admin/receptionist accounts can book, reschedule and cancel.
- Positive integer IDs, valid canonical date/time, and future booking time required.
- Patient, professional, service and professional/service pairing must exist and be active.
- Service duration determines the end time. Rescheduling uses the current duration;
  service edits alone leave historical appointment intervals unchanged.
- Non-cancelled appointments cannot overlap for either patient or professional.
  Intervals are half-open: an appointment starting exactly when another ends is allowed.
- Only booked appointments can be rescheduled, cancelled or completed.
- Cancelled/completed statuses are terminal; cancellation keeps history and releases the slot.
- Only the assigned active clinician account, linked to an active professional, can complete.
- Completion is allowed only at/after the stored end time.
- Trim outcome/notes; outcome required (maximum 2,000 characters); optional notes maximum 5,000.
- Optional follow-up must be a real canonical date on/after the appointment date.
- Completion and exactly one outcome insertion commit together; failed outcome insertion
  rolls back the status change too.

## Concurrency and errors
BEGIN IMMEDIATE acquires the write lock before reading eligibility/availability.
Competing writers wait up to the connection timeout (5 seconds) and then either
recheck the committed state or raise DatabaseOperationError if the lock times out.
No silent retry is attempted. All writes commit or roll back together.
BookingValidationError handles invalid rules, BookingConflict handles overlap,
BookingPermissionError handles forbidden actors, and RecordNotFound handles absent IDs.
Database constraints and database error translation remain the final safety layer.

## Run and verify
```powershell
python scripts/demo_booking.py
python -m unittest discover -s tests -v
```
The demo uses a fixed clock, entirely synthetic records and temporary active identities
inside a disposable database. It does not activate the local seeded accounts or alter
local sample data. Actual output is saved in evidence/booking-demo-output.txt.

Remaining work includes password hashing/login/session protection, general patient/contact
validation, permission-protected screens, query dashboards and performance evaluation.
Direct SQL bypasses service rules; this is a controlled local application, not a database
security boundary against arbitrary database-file access.
