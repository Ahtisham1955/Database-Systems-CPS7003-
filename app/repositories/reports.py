"""Read-only report queries, each with fixed SQL and bound filter values."""
from app.database import PROJECT_ROOT
from app.repositories.records import database_session

REPORTS=('overview','services','staff','cancellations','patients','followups')


class ReportPermissionError(PermissionError):
    pass


class ReportRepository:
    def __init__(self,database):
        self.database=database

    def run(self,actor_id,parameters):
        with database_session(self.database) as db:
            # One snapshot for authorisation and all report tables.
            db.execute('BEGIN')
            actor=db.execute("SELECT id FROM users WHERE id=? AND is_active=1 AND role IN ('admin','receptionist')",(actor_id,)).fetchone()
            if actor is None:
                raise ReportPermissionError('Administrative reporting requires an active admin or receptionist')
            root=PROJECT_ROOT/'queries'
            scope=(root/'report_scope.sql').read_text(encoding='utf-8')
            return {name:[dict(row) for row in db.execute(scope+(root/f'report_{name}.sql').read_text(encoding='utf-8'),parameters)] for name in REPORTS}
