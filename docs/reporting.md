# Administrative reports and advanced SQL

## Use
Run the Flask app as described in login-security.md and open Reports in the navigation.
Only active admin/receptionist accounts can access this screen. Clinicians retain
their own schedule view, without access to organisation-wide administrative reports.

Optional from/through dates are inclusive UTC calendar dates. Either bound may be
omitted. The minimum-service-appointments field affects only the service activity
HAVING clause; it does not change other reports. Blank dates mean all dates.
Invalid dates, reversed windows and invalid minimum counts return a labelled form error.

## Six queries and assessment coverage
| Report | SQL file after shared report_scope.sql | Techniques and purpose |
| --- | --- | --- |
| Overview | report_overview.sql | COUNT/DISTINCT, conditional SUM, AVG, NULLIF/COALESCE; totals and rates |
| Service activity | report_services.sql | LEFT JOIN, GROUP BY, HAVING, SUM/AVG/MIN/MAX; include unused services when minimum=0 |
| Staff workload | report_staff.sql | CTE, aggregate then DENSE_RANK window function; rank by non-cancelled appointment count |
| Monthly cancellations | report_cancellations.sql | Date grouping and conditional sums; grouped by scheduled month |
| Patient activity | report_patients.sql | JOIN, GROUP BY, conditional MIN/MAX; latest completed and next booked in the date window |
| Follow-up review | report_followups.sql | Multi-table JOIN and correlated NOT EXISTS; review follow-ups without a matching future booked appointment |

Queries also demonstrate parameterised filtering and deterministic ORDER BY.
The required aggregates are used where meaningful; no artificial financial SUM is
invented because the scenario does not define prices or charges.
These files support brief requirements F07/F08 and the advanced-query/data-access criteria.
A completed report and performance evaluation are separate remaining deliverables.

## Metric definitions and limitations
- Duration comes from persisted ends_at minus starts_at, rounded in minutes;
  changing service defaults does not rewrite historical measurements.
- Non-cancelled means booked or completed. These minutes represent scheduled
  workload, not actual time spent treating patients.
- Cancellation percentage is cancelled / all appointments * 100. No visits means
  an undefined rate/average, displayed as Not available rather than a misleading zero.
- Service first/last scheduled dates include all statuses in the filtered window.
- Rank ties are preserved; names/IDs provide deterministic display order. Capacity,
  working hours and availability data do not exist, so no occupancy percentage is claimed.
- Patient last-completed and next-booked values are limited to the selected
  appointment date window; next-booked must also be on/after the snapshot timestamp.
- The follow-up table uses the selected range on follow_up_date rather than visit
  start. A future booked appointment on/after that date for the same patient counts
  as a match, regardless of professional/service. Cancelled or past bookings do not.
  This is a simple administrative heuristic requiring review, not clinical guidance.
- Original outcomes and administrative notes are not returned in report tables.
  The follow-up list contains only patient/professional name, reference and date.
- Reports include inactive historical entities; they do not silently discard history.

## Layers and integrity
Presentation: reports.html and the /reports route.
Business: ReportService validates inputs and supplies reproducible UTC snapshot time.
Data access: ReportRepository reads fixed SQL with named bound parameters.
Storage: existing SQLite schema; no migration or data mutation is required.
The repository rechecks the actor against persisted active account roles and runs
all six reports inside one read transaction for a consistent snapshot. Role checks
are also enforced at the route. SQL identifiers come only from fixed source files.

## Reproduce evidence
```powershell
.\.venv\Scripts\python.exe scripts/demo_reports.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
npm.cmd run build:css
```
The demo creates a temporary database, loads synthetic records and temporarily
activates a receptionist solely inside that database. Its clock is fixed at
2026-12-02 09:00:00 UTC so results are reproducible. No local staff account is
activated and the actual project database is untouched.
See evidence/reports-results.json for actual output and reporting-test-output.txt
for complete regression results. The source SQL lives under queries/report_*.sql.

## Verified sample results
3 appointments, 3 distinct patients, 1 booked, 1 completed, 1 cancelled;
cancellation rate 33.33%; average non-cancelled duration 17.5 minutes.
General Check-up has 2 appointments but only 20 non-cancelled minutes.
Both professionals rank 1 because each has one non-cancelled appointment.
Sana Example has one upcoming follow-up on 15 December 2026 and no matching booking.
These are fixture results, not operational healthcare observations.

## Remaining work
Measured optimisation/EXPLAIN QUERY PLAN, final integrated verification and the
report/submission package remain. Query correctness tests do not establish
large-dataset performance. Do not claim a grade or speed improvement without evidence.
