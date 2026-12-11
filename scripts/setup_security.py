"""Add security tables without resetting existing clinic records."""
from pathlib import Path
import secrets
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.repositories.auth import migrate_security
from app.services.auth import (
    AuthService,
    DEFAULT_ADMIN_USERNAME,
    DEFAULT_RECEPTION_USERNAME,
    DEFAULT_DOCTOR_USERNAME,
)

if __name__=='__main__':
    changed=migrate_security()
    print('Security schema v2 applied.' if changed else 'Security schema v2 already present; unchanged.')
    auth=AuthService(secret=secrets.token_hex(32))
    for label,username,ensure in (
        ('admin',DEFAULT_ADMIN_USERNAME,auth.ensure_default_admin),
        ('receptionist',DEFAULT_RECEPTION_USERNAME,auth.ensure_default_reception),
        ('clinician',DEFAULT_DOCTOR_USERNAME,auth.ensure_default_doctor),
    ):
        user_id,created=ensure()
        if created:
            print(f'Created static {label} account {username} (id {user_id}).')
        else:
            print(f'Static {label} account {username} (id {user_id}) already exists; unchanged.')
