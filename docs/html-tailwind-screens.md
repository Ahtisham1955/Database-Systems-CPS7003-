# HTML and Tailwind screens

## Implemented
- Responsive login, authenticated layout, sidebar/mobile navigation and overview.
- Dashboard totals and next five future booked appointments, scoped to the user's role.
- Patient directory with search/pagination; create, edit, active status and confirmation-based deletion.
- Staff/service directories; admin-only editing and professional/service assignment checkboxes.
- Appointment search/status filters, booking, rescheduling and cancellation confirmation.
- Clinician-only completion and outcome views, restricted to the assigned professional.
- Clear empty/error/success states, labels, keyboard focus and mobile single-column forms.

All mutations use POST and retain global CSRF protection. GET confirmation screens
never mutate records. Role restrictions run on the server, not only in navigation.
Patient birth-date/email and record/service input checks run in the business layer.
SQL stays in repositories; appointment workflows reuse transactional BookingService.
Referenced records cannot be deleted: the interface explains how to deactivate them.
Deactivating professional/service pairings retains historical references.

## Run
Follow docs/login-security.md to install Python dependencies, initialise/migrate
the database and create your own staff account. Then:
```powershell
.\.venv\Scripts\python.exe run.py
```
Open http://127.0.0.1:5000/login. No default account/password is supplied.
Existing demo accounts remain inactive. No user credentials were created in the
project's actual database during visual checks; preview used a disposable database.

## Tailwind build
Tailwind CLI and Tailwind CSS are development dependencies pinned by package-lock.json.
```powershell
npm.cmd ci
npm.cmd run build:css
```
Source: app/static/src/input.css. Generated asset: app/static/css/app.css.
The compiled asset is included with the project, so Node/npm are not required
just to run the Python application. Rebuild after changing templates or CSS.
All CSS is served locally; no CDN, remote fonts or JavaScript runtime is used.
The CSP remains compatible with self-hosted CSS and no executable scripts.
Primary build reference: https://tailwindcss.com/docs/installation/tailwind-cli

## Actual verification
59 tests passed: 50 existing plus 9 screen integration tests. Captured output:
evidence/ui-test-output.txt. Tests cover real HTML form CRUD, permissions,
appointment lifecycle, validation, CSRF, safe deletion and outcome HTML escaping.
A rejected-host error-page regression found by the suite was corrected; the final
full run passed. The rejected host returns a minimal 400 without generating links.

Browser checks used an isolated localhost preview: sign-in succeeded, dashboard
rendered all 3 sample appointments' counts, patient directory showed 3 records,
and the patient form was inspected at desktop size and a 390x844 mobile viewport.
Inputs, date picker and save/cancel controls fit the mobile form. The account
header was then compacted for mobile; viewport overrides were reset after checks.
See evidence/ui-visual-review.md for final visual observations.

## Remaining scope
Advanced reporting queries, measured performance optimisation, final integrated
verification and the assessment report/submission package remain. Administrative
user provisioning is still a local CLI, not a public registration screen.

Final affected-screen check after mobile layout, footer and pagination refinements:
9 HTML workflow tests passed in 15.115s. Local database still has 3 patients,
3 appointments and 0 active accounts. Temporary preview server was stopped.
