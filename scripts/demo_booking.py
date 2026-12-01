"""Fixed-clock synthetic booking demonstration in a disposable database."""
from contextlib import closing
from datetime import datetime
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import initialize_database, connect_database
from app.seed import seed_database
from app.services.booking import BookingService, BookingConflict


def main():
    with tempfile.TemporaryDirectory() as folder:
        database=Path(folder)/'booking-demo.sqlite3'
        initialize_database(database)
        seed_database(database)
        # Demo-only active identities; no passwords/login accounts are provisioned.
        with closing(connect_database(database)) as db,db:
            db.execute('UPDATE users SET is_active=1')
        service=BookingService(database,clock=lambda:datetime(2026,12,2,9))
        args=dict(actor_id=2,patient_id=1,professional_id=10,service_id=1,starts_at='2026-12-10 10:00:00')
        first=service.book(**args)
        print(f"BOOKED {first['id']}: {first['starts_at']} to {first['ends_at']} UTC")
        try:
            service.book(**{**args,'patient_id':2,'starts_at':'2026-12-10 10:10:00'})
        except BookingConflict as error:
            print(f"OVERLAP REJECTED: {error}")
        service.cancel(first['id'],actor_id=2)
        print(f"CANCELLED {first['id']}: history retained")
        second=service.book(**args)
        print(f"REBOOKED {second['id']}: cancelled slot available")
        changed=service.reschedule(second['id'],actor_id=2,starts_at='2026-12-10 11:00:00')
        print(f"RESCHEDULED {second['id']}: {changed['starts_at']} UTC")
        later=BookingService(database,clock=lambda:datetime(2026,12,10,12))
        completed=later.complete(second['id'],actor_id=3,outcome='Synthetic visit completed',follow_up_date='2026-12-15')
        with closing(connect_database(database)) as db:
            count=db.execute('SELECT COUNT(*) FROM appointment_records WHERE appointment_id=?',(second['id'],)).fetchone()[0]
        print(f"COMPLETED {completed['id']}: outcome records={count}")
    print('Disposable demo finished; local project seed data unchanged.')


if __name__ == '__main__':
    main()
