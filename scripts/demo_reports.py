"""Reproducible report results from an isolated, synthetic database."""
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import initialize_database,connect_database
from app.seed import seed_database
from app.services.reports import ReportService

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        database=Path(folder)/'reports.sqlite3'
        initialize_database(database);seed_database(database)
        # Temporary actor activation for offline evidence only; no local login credentials.
        with closing(connect_database(database)) as db,db:
            db.execute('UPDATE users SET is_active=1 WHERE id=2')
        report=ReportService(database,clock=lambda:datetime(2026,12,2,9)).run(2)
        print(json.dumps(report,indent=2))
