# Login/security verification

Actual execution on 2 December 2026, project Python virtual environment.
Full suite: .venv/Scripts/python.exe -m unittest discover -s tests -v
Observed: Ran 50 tests in 6.113s; OK (38 existing + 12 security integration tests).
After adding malformed Unicode CSRF rejection, affected security suite was rerun:
Ran 12 tests in 4.767s; OK. No other application logic changed after the full run.

| Case | Expected and observed |
| --- | --- |
| Password storage | scrypt hash differs from password and verifies; invalid usernames/password lengths/roles rejected |
| Migration | Version 2 repeat-safe, clinic records preserved, fixture rerun 18 unchanged |
| Sessions | Database stores token digest; 30-minute expiry; revoked sessions rejected |
| Login rotation | New token replaces/revokes previous login token |
| Credential errors | Wrong, unknown and inactive credentials produce the same generic message |
| Throttling | Fifth failed account attempt persists; next correct attempt blocked even from another IP/service instance; window expiry permits login |
| Account edits | Changed role and deactivation affect existing session on next lookup |
| CSRF/cookies | Missing/malformed Unicode token rejected; token rotates on login; HttpOnly/SameSite cookie present |
| Logout/replay | Logout GET denied, POST requires CSRF, old logged-out signed cookie rejected |
| Ownership | Clinician with no own appointments sees no other schedules; cannot book or complete another professional's appointment |
| Trusted actor | Reception can book; actor_id injection rejected; saved author comes from authenticated session |
| Headers/deployment config | No-store/CSP/frame denial; untrusted host rejected; production requires explicit secret and Secure cookie |

Local database smoke checks: migration applied, repeat unchanged; login GET 200;
anonymous appointments API 401; schema version 2; 3 appointments preserved;
integrity ok; zero foreign-key violations. Local seeded accounts remain inactive.
No real staff password was provisioned or printed. Use interactive create_user.py.

These are observed prototype controls and tests, not a security certification.
