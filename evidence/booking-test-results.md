# Booking verification

Actual execution on 2 December 2026:
python -m unittest discover -s tests -v
Ran 38 tests in 1.391s; OK. 26 existing tests plus 12 booking tests passed.

| Test | Expected and observed |
| --- | --- |
| Valid booking/back-to-back | 20-minute interval calculated; adjacent booking accepted |
| Patient/professional overlap | Same doctor or same patient with overlapping times rejected |
| Cancellation/terminal status | Cancelled slot reusable; repeated cancellation/rescheduling rejected |
| Reschedule | Self excluded from overlap; conflicting move rejected with old time retained |
| Duration edits | Existing end unchanged; rescheduling recalculates end |
| Invalid inputs | Impossible/noncanonical/past dates, boolean ID, missing pairing and missing appointment rejected |
| Inactive entities | Inactive patient/professional/service/pairing each rejected |
| Account permissions | Clinician booking, inactive receptionist and missing actor rejected |
| Complete | Status completed with exactly one trimmed outcome; later cancellation rejected |
| Completion validation | Early completion, wrong actor and invalid follow-up/outcome rejected |
| Atomic rollback | Injected outcome-write failure leaves status booked and creates no outcome |
| Concurrent booking | Two threads request same slot; exactly one booked, one conflict, one persisted row |

Tests use temporary SQLite files; no original sample records were modified.
Authentication, web UI and performance are not covered by these results.
