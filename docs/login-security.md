# Login and security

## Run locally (PowerShell, from the project directory)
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
On an existing project database, skip init_db.py: it deliberately refuses overwrites.
The local database has already been seeded and migrated to security version 2.
Set your own 12-128-character password at the hidden prompts; no password is
accepted in CLI arguments, written to documentation or committed. No active staff
account was automatically created. The original four demo accounts remain inactive.
Visit http://127.0.0.1:5000/login. The server binds only to loopback, without debug mode.

## Other local accounts
```powershell
.\.venv\Scripts\python.exe scripts/create_user.py reception --role receptionist
```
For a clinician, first create an eligible professional record. Example command
for a new clinician linked to professional 20:
```powershell
.\.venv\Scripts\python.exe scripts/create_user.py clinician20 --role clinician --professional-id 20
```
The professional must already exist and not already have an account. Existing
sample professionals have inactive demo accounts, so the UNIQUE constraint blocks
creating another account for them. Do not manually activate sentinel-hash accounts.
There is no public signup or password-reset flow in this prototype.
The local CLI is administrator provisioning, not a web endpoint.

## Implemented controls
- Salted scrypt password hashing through Werkzeug; only hashes stored.
- Generic credential errors for unknown, wrong-password and inactive accounts.
- Persistent throttling: 5 failed attempts per account or 25 per IP in 15 minutes.
  Account/IP keys are HMACs, not raw usernames/IP addresses in the throttle table.
- Random server-side session tokens; only token digests stored in SQLite.
- Signed HttpOnly/SameSite=Lax cookie contains token/CSRF state, not records or hashes.
- 30-minute absolute server expiry, login token/CSRF rotation, logout revocation.
  Replayed logged-out cookies fail; account deactivation/role edits apply on next request.
- CSRF token required on every POST/PUT/PATCH/DELETE, including login/logout.
- Booking actor ID comes exclusively from the authenticated server session.
- Admin/receptionist booking permissions; clinician ownership on completion and
  clinician schedule reads. Appointment list does not return clinical outcome notes.
- No-store cache headers, CSP, frame denial, MIME-sniff protection, trusted hosts,
  request-body limit and Jinja HTML escaping.
- Existing parameterised SQL, allowlists and database constraints remain in use.

## Schema migration
app/security-schema.sql adds auth_sessions and login_attempts; user_version becomes 2.
The seven clinic tables and records remain intact. Migration is transactional and
repeat-safe; it refuses unsupported schema versions. Fresh database initialisation
still produces version 1; run setup_security.py to upgrade it. Seed loader accepts
versions 1/2. Login, not seeding, creates expiring sessions and throttle records.
Sessions use ON DELETE CASCADE for ephemeral login state; clinic-history foreign
keys retain RESTRICT. The updated ER diagram includes both security tables.

## Local development versus deployment
Local HTTP uses a generated persistent secret in ignored instance/session-secret.
Production mode (APP_ENV=production) requires SECRET_KEY explicitly (32+ characters),
sets Secure cookies and HSTS. Configure an approved trusted host, HTTPS termination
and a production WSGI server before deployment; run.py is local development only.
Do not commit instance/, .env or .venv. Only synthetic healthcare data is in scope.
Throttling can temporarily block an account after deliberate failures; MFA,
password recovery, a complete edit audit log, and distributed abuse protection are
future work. Security tests demonstrate these controls, not a security certification.

## Current interface scope
Minimal HTML login/logout pages and protected booking JSON endpoints are available.
HTML/Tailwind dashboard, record management and appointment forms are now implemented; see html-tailwind-screens.md.
The repositories are internal APIs, not separately authenticated network endpoints.
No SQLAlchemy/pytest migration is needed for these requirements: the current dedicated
Python data access layer and unittest suite are retained.

## Verify
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
See evidence/security-results.md and evidence/security-test-output.txt.

## Primary implementation references
- Flask security guidance: https://flask.palletsprojects.com/en/stable/web-security/
- Werkzeug password hashing: https://werkzeug.palletsprojects.com/en/stable/utils/#werkzeug.security.generate_password_hash
