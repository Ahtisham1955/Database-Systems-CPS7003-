# Final verification - 2 December 2026

## Clean-source acceptance
A new source copy excluded .git, .venv, node_modules, instance, prior evidence,
.env files and prior databases. It reused the existing pinned Python environment.
Actual setup commands all returned exit code 0:
- scripts/init_db.py
- scripts/seed_db.py
- scripts/setup_security.py
- scripts/optimise_db.py (3 installed)
- scripts/optimise_db.py (0 installed on repeat)

The complete test suite then ran from that clean copy:
Ran 87 tests in 42.191s; OK.
Captured output: final-test-output.txt. Setup outputs and source fingerprints:
clean-start-verification.json. No clean dependency download is claimed.

## Test coverage and observed outcomes
| Coverage | Tests | Observed result |
| --- | ---: | --- |
| SQLite schema and constraints | 13 | All passed |
| Synthetic seeding, repeatability and JOIN | 5 | All passed |
| CRUD/data access | 8 | All passed |
| Booking rules and concurrency without optional indexes | 12 | All passed |
| Authentication, CSRF, session and role security | 12 | All passed |
| HTML record/appointment workflows | 9 | All passed |
| Advanced reporting arithmetic, filters and access | 10 | All passed |
| Index install/rollback, bounded reads and database-lock failure | 5 | All passed |
| Booking rules and concurrency with deployed indexes | 12 | All passed |
| Persisted admin/receptionist/clinician acceptance workflow | 1 | Passed |
| Total | 87 | Passed |

The final role workflow creates a service, professional/service pairing and patient,
books a visit, reschedules as receptionist, completes as assigned clinician, checks
outcome privacy and reports as admin, logs out and checks integrity. Invalid role
access, duplicate/invalid inputs, FK protection, failed outcome rollback and lock
errors are exercised by the wider suite. Timing assertions are intentionally absent.

## Performance evidence
performance-candidates.json preserves the initial five-index experiment.
performance-benchmark.json contains the final three-index experiment: raw timings,
SQL/parameters, equivalent result hashes, query plans, versions and file sizes.
Representative read patterns improved, while full-table aggregation remained near
1x. See docs/performance-and-testing.md for exact results and limitations.

## Local data and compatibility
local-optimisation-check.json confirms all application table counts and data hashes
were unchanged by applying indexes twice. Integrity check returned ok; foreign-key
check returned no violations. pip check reported No broken requirements found.
Tailwind CSS build succeeded after the pagination update.

## Limits and outstanding submission work
Passing these tests is evidence of the exercised scenarios, not proof of no bugs,
production-readiness, high concurrency capacity or a guaranteed assessment grade.
Benchmark figures are local warm-cache SELECT medians, not whole-app speedups.
The final assessed report, academic/professional references, critical relational/
NoSQL comparison, rendered diagrams/screenshots and submission packaging are still
part of phase 9. The report PDF must be separate from the software ZIP.
