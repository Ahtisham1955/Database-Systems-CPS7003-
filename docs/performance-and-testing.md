# Measured performance and final verification
## Implemented changes
- Three measured indexes: professional schedule order, patient/professional ownership lookup and appointment date range.
- Dashboard counts are aggregated in SQL; only five upcoming visit rows cross into Python.
- Appointment detail lookup uses an ID and ownership predicate rather than loading the whole schedule.
- Appointment HTML lists use 25-row pages, with total counts and filters preserved.
- A transactional, repeat-safe optimisation command validates existing index definitions and refreshes appointment planner statistics.
## Actual benchmark
On 2 December 2026, two identical temporary SQLite databases contained 40,003 synthetic appointments, 2,003 patients and 102 professionals. The final database adds three indexes. No actual local sample records are changed by the benchmark.
For each query, run three warmups then 25 measurements of execute plus fetchall using perf_counter_ns. Before/after order is shuffled deterministically for each pair. Report medians, store every raw measurement, compare ordered result SHA-256 fingerprints and check database/FK integrity. Python/SQLite versions and platform are recorded in performance-benchmark.json.
| Query pattern | Before median ms | After median ms | Before / after | Same results |
| --- | ---: | ---: | ---: | --- |
| overlap_miss | 8.3853 | 0.4311 | 19.45x | Yes |
| clinician_schedule | 9.6149 | 0.2760 | 34.84x | Yes |
| patient_scope_check | 22.5226 | 0.6103 | 36.90x | Yes |
| date_range | 24.1323 | 0.5849 | 41.26x | Yes |
| whole_table_aggregate | 53.9322 | 52.3349 | 1.03x | Yes |

Database size: 6,873,088 bytes before, 9,986,048 bytes after (45.3% increase). Index build/statistics and SELECT timing are not mixed.

## Why only three indexes?

The initial five-index experiment is preserved in evidence/performance-candidates.json.
The planner chose the three general/composite indexes; the two partial slot indexes
were not selected for these workloads. They were removed to avoid unjustified
storage and update overhead. The final three-index experiment was rerun and saved
separately, rather than combining timings from different datasets or index sets.

The overlap lookup changed from a table scan to a multi-index OR plan. Schedule
ordering no longer needs its previous full scan and temporary sort. Ownership uses
a covering composite index; the direct date range uses a covering date index.
The whole-table aggregate still scans/group-sorts; its approximately 1x result is
not a meaningful optimisation. Raw plans are evidence only: no production logic or
tests depend on SQLite's changeable EXPLAIN text format.

## Interpretation and limits

These are warm, local, single-process SELECT measurements, not HTTP request rates,
cold-cache benchmarks, concurrent load results or guaranteed hardware-independent
speedups. The queries are representative access patterns; the date-range benchmark
is a direct range lookup, not the entire optional-filter reporting query. Full
reports still process all matching records, so no 19-41x report-page claim is made.

Indexes cost disk space and maintenance work on writes. This experiment measures
SELECT latency and file size, not durable INSERT/UPDATE throughput; write-cost
conclusions are therefore qualitative. The candidate and final experiments differ
in runtime conditions, so compare before/after within each experiment only.

A preliminary unbounded all-patient correlated-scan run was stopped as unnecessarily
expensive; it is not part of the saved timing results. The final bounded ownership
check, dataset, SQL and parameters are explicit in the recorded evidence.

Pagination and bounded dashboard results reduce transfer/materialisation. Counts
and broad text searches/reports can still require scans. The internal JSON schedule
endpoint remains unpaginated; it is not the bounded HTML list. SQLite still permits
one writer at a time. These are clear limitations for future scaling work, not
reasons to weaken the transaction/concurrency rules.

## Apply and reproduce

From the project folder:
```powershell
.\.venv\Scripts\python.exe scripts/optimise_db.py
.\.venv\Scripts\python.exe scripts/benchmark_database.py --output evidence/performance-benchmark.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

optimise_db.py adds indexes to an existing schema-v1/v2 database without resetting
records or changing user_version. It refuses conflicting index definitions and
rolls back the whole installation. It is explicit so the before/after experiment
can reproduce an unindexed baseline. ANALYZE creates SQLite's internal statistics
table; the seven clinic and two security tables remain unchanged.

## Final verification scope

See evidence/final-test-output.txt and clean-start-verification.json for observed
results from a fresh source copy. The clean copy excludes prior databases, secrets,
Git metadata and Node dependencies, but deliberately reuses the existing pinned
Python environment; it is not a claim of a clean dependency download.

Checks include all previous schema/CRUD/SQL/security/UI/report tests, repeat-safe
indexing, conflicting-index rollback, indexed booking/concurrency, lock timeout
handling, bounded pagination/dashboard results and one complete three-role persisted
workflow. No timing thresholds are asserted in tests because machine load varies.

Only the final report/submission phase remains after this verification step.

## Primary technical references

- SQLite EXPLAIN QUERY PLAN: https://www.sqlite.org/eqp.html
- SQLite partial indexes (evaluated candidates): https://www.sqlite.org/partialindex.html

Observed final result: **87 tests passed in 42.191s**. All fresh-copy setup commands succeeded. See [final verification](../evidence/final-verification.md). Local application data remained unchanged after installing indexes; dependency compatibility check passed.
