# Role-specific dashboards

The authenticated root route selects one of three separate HTML templates.
The backend derives the role from the authenticated database user, not a URL,
form field or browser toggle. Existing route/action permissions remain enforced.

## Admin
Management overview: active patients, professionals, services and staff accounts;
appointment-history totals; staff/services/patient-directory/report shortcuts;
and the next five booked appointments across the centre. No clinical notes are
included in the management overview. Account provisioning remains the local CLI.

## Receptionist
Front-desk overview: today's booked slots, all future booked appointments,
registrations today and cancelled slots scheduled today. Actions focus on booking,
registering/finding patients, rescheduling and cancellation. Today's schedule and
next bookings are bounded to five rows each. There are no staff/service editing
controls, although existing read-only directory access remains available.
Cancellation counts refer to scheduled date, not cancellation-action date.

## Clinician / doctor
Own-record overview only: today's non-cancelled visits, ended booked visits awaiting
completion, completed visits and upcoming follow-up dates. Separate lists show up
to five pending visits, next appointments and follow-ups. Every clinical query
includes the authenticated professional ID. A future appointment has no completion
shortcut on the dashboard; BookingService still validates completion on the server.
Follow-ups are dates on the clinician's completed records; this is not an assertion
that a new booking is missing. No centre-wide report, registration or booking controls.

## Dates, data and tests
All day windows use UTC with an inclusive midnight start and exclusive next-day
midnight. Pending means booked with ends_at <= the current timestamp. Existing
records and credentials are unchanged; no migration is required.
New tests verify all three layouts/actions, exact metrics on synthetic fixtures,
clinical ownership, pending-versus-future completion links, empty states and UTC
boundaries. Full observed output: evidence/dashboard-test-output.txt.

After pulling source updates, restart the Flask server. Tailwind CSS is precompiled;
run npm.cmd run build:css after template/style edits.

Final observed regression result: 93 tests passed in 50.777s. Existing local accounts and appointment history were preserved.
