"""Index correctness, bounded reads and failure handling; no timing assertions."""
from contextlib import closing
from datetime import datetime,timedelta
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import test_booking
from app.database import connect_database,initialize_database
from app.seed import seed_database
from app.repositories.maintenance import install_indexes
from app.repositories.screens import ScreenRepository
from app.repositories.records import DatabaseOperationError
from app.services.booking import BookingService
from app.services.reports import ReportService


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'performance.sqlite3'
        initialize_database(self.path);seed_database(self.path)
        with closing(connect_database(self.path)) as db,db:
            db.execute('UPDATE users SET is_active=1')

    def test_repeat_safe_index_install_and_unchanged_reports(self):
        service=ReportService(self.path,clock=lambda:datetime(2026,12,2,9))
        before=service.run(2)
        self.assertEqual(install_indexes(self.path),3)
        self.assertEqual(install_indexes(self.path),0)
        self.assertEqual(service.run(2),before)
        with closing(connect_database(self.path)) as db:
            indexes=[row for row in db.execute('PRAGMA index_list(appointments)') if row['name'].startswith('idx_appointments_')]
            self.assertEqual(len(indexes),3)
            self.assertEqual(sum(row['partial'] for row in indexes),0)
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],1)
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_conflicting_index_rolls_back_whole_install(self):
        with closing(connect_database(self.path)) as db:
            db.execute('CREATE INDEX idx_appointments_start ON appointments(id)')
        with self.assertRaisesRegex(ValueError,'Conflicting'):
            install_indexes(self.path)
        with closing(connect_database(self.path)) as db:
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='idx_appointments_professional_schedule'").fetchone())
            self.assertEqual(db.execute('SELECT COUNT(*) FROM appointments').fetchone()[0],3)

    def test_unsupported_schema_rejected(self):
        with closing(connect_database(self.path)) as db:
            db.execute('PRAGMA user_version=99')
        with self.assertRaises(ValueError):
            install_indexes(self.path)

    def test_bounded_page_dashboard_and_direct_lookup_preserve_scope(self):
        install_indexes(self.path)
        with closing(connect_database(self.path)) as db,db:
            for i in range(30):
                start=datetime(2098,1,1,10)+timedelta(days=i)
                db.execute("INSERT INTO appointments VALUES (?,?,10,1,?,?,'booked',2,?,?)",(1000+i,1,start.strftime('%Y-%m-%d %H:%M:%S'),(start+timedelta(minutes=20)).strftime('%Y-%m-%d %H:%M:%S'),'2026-12-02 09:00:00','2026-12-02 09:00:00'))
        repo=ScreenRepository(self.path)
        admin={'role':'admin','professional_id':None}
        clinician={'role':'clinician','professional_id':11}
        first,total=repo.appointment_page(admin,page=1)
        second,total2=repo.appointment_page(admin,page=2)
        self.assertEqual((len(first),len(second),total,total2),(25,8,33,33))
        self.assertFalse({row['id'] for row in first}&{row['id'] for row in second})
        all_rows=repo.appointment_rows(admin)
        now='2026-12-02 09:00:00'
        expected=sorted([row for row in all_rows if row['status']=='booked' and row['starts_at']>=now],key=lambda row:(row['starts_at'],row['id']))[:5]
        dashboard=repo.dashboard(admin,now)
        self.assertEqual(dashboard['rows'],expected)
        self.assertEqual(dashboard['total'],33)
        self.assertEqual(dashboard['counts']['booked'],31)
        self.assertIsNone(repo.appointment_for_user(clinician,101))
        self.assertEqual(repo.appointment_for_user(clinician,102)['id'],102)
        self.assertEqual(repo.dashboard(clinician,now)['total'],1)

    def test_database_lock_is_reported_without_partial_booking(self):
        install_indexes(self.path)
        lock=connect_database(self.path);self.addCleanup(lock.close)
        lock.execute('BEGIN IMMEDIATE')
        def short_timeout(path):
            db=connect_database(path);db.execute('PRAGMA busy_timeout=50');return db
        with patch('app.repositories.records.connect_database',side_effect=short_timeout):
            with self.assertRaises(DatabaseOperationError):
                BookingService(self.path,clock=lambda:datetime(2026,12,2,9)).book(actor_id=2,patient_id=1,professional_id=10,service_id=1,starts_at='2099-01-01 10:00:00')
        lock.rollback()
        self.assertEqual(lock.execute('SELECT COUNT(*) FROM appointments').fetchone()[0],3)


class IndexedBookingTests(test_booking.BookingTests):
    """Run the actual lifecycle/concurrency suite again with the deployed indexes."""
    def setUp(self):
        super().setUp()
        install_indexes(self.path)
