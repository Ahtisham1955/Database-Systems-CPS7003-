# Reporting verification - 2 December 2026

Complete regression command: .venv/Scripts/python.exe -m unittest discover -s tests -v
Actual result: Ran 69 tests in 23.402s; OK (59 existing + 10 report tests).
Captured complete output: reporting-test-output.txt.
Targeted report suite: Ran 10 tests in 4.451s; OK.
Actual deterministic report output: reports-results.json.
Exact executable SQL plus bound parameter values: reports-sql-catalogue.md.

| Case | Input | Expected | Actual |
| --- | --- | --- | --- |
| Overview | Original synthetic fixtures | 3 appointments; 1 each status; 33.33% cancelled; 17.5 average minutes | Matched |
| Historical duration/HAVING | Change default duration; add unused service; minimum=2 | Historical minutes unchanged; unused counted at zero; only General Check-up passes minimum | Matched |
| Ranking | Two tied staff plus unused staff | Ranks 1,1,2 | Matched |
| Date boundaries | From/through 2026-12-01 | Exactly the completed visit; inclusive end date | Matched |
| Patient activity | Fixed 2026-12-02 snapshot | Ali next booked Dec 8; Sana last completed Dec 1; cancelled visit not upcoming | Matched |
| Correlated follow-up | Add future booking outside due-date window, then cancel | Candidate disappears while booked and returns after cancellation | Matched |
| Empty window | January 2099 | Zero totals, undefined average/rate, empty activity tables | Matched |
| Invalid filters | Impossible/reversed dates, SQL-looking text, bool/negative minimum | Validation rejects; database records intact | Matched |
| Repository roles | Active receptionist vs inactive/missing/clinician | Reception allowed; others denied | Matched |
| HTML roles/content | Admin then clinician; invalid form | Admin sees reports; clinician 403/no nav; no outcome notes/password data; invalid dates 400 | Matched |

Chrome visual review used disposable synthetic preview data. Login and Reports
navigation succeeded. Desktop showed date/count filters, four metric cards and
five report tables. Mobile viewport 390x844 produced root clientWidth=375 and
scrollWidth=375, so wide tables remain contained rather than widening the page.
Sidebar account area follows navigation without overlapping the new Reports link.
Viewport override reset, preview tab closed and preview server stopped.
No screenshots were saved as standalone image files.

Tailwind production CSS build succeeded. Style-only sidebar adjustments followed
the full test run; report/business logic was unchanged. Performance measurement is
the next phase; none of these results claims large-dataset speed or a grade.
