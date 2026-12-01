"""Add security tables without resetting existing clinic records."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.repositories.auth import migrate_security
if __name__=='__main__':
    changed=migrate_security()
    print('Security schema v2 applied.' if changed else 'Security schema v2 already present; unchanged.')
