"""Booking rules, atomicity and concurrent availability checks."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime
from pathlib import Path
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from app.database import initialize_database, connect_database
from app.seed import seed_database
from app.repositories.records import DataIntegrityError, RecordNotFound
from app.services.booking import BookingService, BookingConflict, BookingPermissionError, BookingValidationError


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'booking.sqlite3'
        initialize_database(self.path)
        seed_database(self.path)
        # Activate fixture identities only in this isolated test DB; no login is claimed.
        with closing(connect_database(self.path)) as db, db:
            db.execute('UPDATE users SET is_active=1')
        self.service=BookingService(self.path,clock=lambda:datetime(2026,12,2,9))

    def book(self, **changes):
        args=dict(actor_id=2,patient_id=1,professional_id=10,service_id=1,starts_at='2026-12-10 10:00:00')
        args.update(changes)
        return self.service.book(**args)

    def test_valid_booking_and_back_to_back(self):
        a=self.book()
        self.assertEqual(a['ends_at'],'2026-12-10 10:20:00')
        b=self.book(patient_id=2,starts_at=a['ends_at'])
        self.assertEqual(b['status'],'booked')
        self.assertEqual(b['created_by_user_id'],2)

    def test_professional_and_patient_overlap_rejected(self):
        self.book()
        with self.assertRaises(BookingConflict):
            self.book(patient_id=2,starts_at='2026-12-10 10:10:00')
        with self.assertRaises(BookingConflict):
            self.book(professional_id=11,service_id=2,starts_at='2026-12-10 10:10:00')

    def test_cancelled_slot_reusable_and_terminal(self):
        a=self.book()
        self.service.cancel(a['id'],actor_id=2)
        self.book()
        with self.assertRaises(BookingValidationError):
            self.service.cancel(a['id'],actor_id=2)
        with self.assertRaises(BookingValidationError):
            self.service.reschedule(a['id'],actor_id=2,starts_at='2026-12-11 10:00:00')

    def test_reschedule_excludes_self_and_conflict_preserves_old_slot(self):
        a=self.book()
        self.service.reschedule(a['id'],actor_id=2,starts_at=a['starts_at'])
        self.book(patient_id=2,starts_at='2026-12-10 11:00:00')
        with self.assertRaises(BookingConflict):
            self.service.reschedule(a['id'],actor_id=2,starts_at='2026-12-10 11:00:00')
        with closing(connect_database(self.path)) as db:
            self.assertEqual(db.execute('SELECT starts_at FROM appointments WHERE id=?',(a['id'],)).fetchone()[0],a['starts_at'])

    def test_duration_change_only_affects_new_or_rescheduled_booking(self):
        a=self.book()
        with closing(connect_database(self.path)) as db, db:
            db.execute('UPDATE services SET duration_minutes=30 WHERE id=1')
        with closing(connect_database(self.path)) as db:
            self.assertEqual(db.execute('SELECT ends_at FROM appointments WHERE id=?',(a['id'],)).fetchone()[0],a['ends_at'])
        updated=self.service.reschedule(a['id'],actor_id=2,starts_at=a['starts_at'])
        self.assertEqual(updated['ends_at'],'2026-12-10 10:30:00')

    def test_invalid_dates_past_ids_and_pairing(self):
        for value in ('2026-02-30 10:00:00','2026-12-1 10:00:00','2026-12-01 10:00:00',None):
            with self.subTest(value=value),self.assertRaises(BookingValidationError):
                self.book(starts_at=value)
        with self.assertRaises(ValueError):
            self.book(patient_id=True)
        with self.assertRaises(BookingValidationError):
            self.book(professional_id=11,service_id=1)
        with self.assertRaises(RecordNotFound):
            self.service.cancel(9999,actor_id=2)

    def test_all_inactive_entities_rejected(self):
        for table,where in [('patients','id=1'),('professionals','id=10'),('services','id=1'),('professional_services','professional_id=10 AND service_id=1')]:
            with self.subTest(table=table):
                with closing(connect_database(self.path)) as db,db:
                    db.execute(f'UPDATE {table} SET is_active=0 WHERE {where}')
                with self.assertRaises(BookingValidationError):
                    self.book()
                with closing(connect_database(self.path)) as db,db:
                    db.execute(f'UPDATE {table} SET is_active=1 WHERE {where}')

    def test_actor_roles_and_inactive_accounts(self):
        with self.assertRaises(BookingPermissionError):
            self.book(actor_id=3)
        with closing(connect_database(self.path)) as db,db:
            db.execute('UPDATE users SET is_active=0 WHERE id=2')
        with self.assertRaises(BookingPermissionError):
            self.book()
        with self.assertRaises(BookingPermissionError):
            self.book(actor_id=999)

    def test_complete_with_outcome_and_no_second_transition(self):
        a=self.book()
        later=BookingService(self.path,clock=lambda:datetime(2026,12,10,11))
        row=later.complete(a['id'],actor_id=3,outcome='  Demo completed  ',follow_up_date='2026-12-15')
        self.assertEqual(row['status'],'completed')
        with closing(connect_database(self.path)) as db:
            record=db.execute('SELECT * FROM appointment_records WHERE appointment_id=?',(a['id'],)).fetchone()
            self.assertEqual(record['outcome'],'Demo completed')
            self.assertEqual(record['recorded_by_user_id'],3)
        with self.assertRaises(BookingValidationError):
            later.cancel(a['id'],actor_id=2)

    def test_completion_permissions_time_and_follow_up(self):
        a=self.book()
        with self.assertRaises(BookingValidationError):
            self.service.complete(a['id'],actor_id=3,outcome='Done')
        later=BookingService(self.path,clock=lambda:datetime(2026,12,10,11))
        for actor_id in (1,2,4):
            with self.subTest(actor=actor_id),self.assertRaises(BookingPermissionError):
                later.complete(a['id'],actor_id=actor_id,outcome='Done')
        for follow in ('2026-02-30','2026-12-09','2026-12-1',123):
            with self.subTest(follow=follow),self.assertRaises(BookingValidationError):
                later.complete(a['id'],actor_id=3,outcome='Done',follow_up_date=follow)
        with self.assertRaises(BookingValidationError):
            later.complete(a['id'],actor_id=3,outcome=' ')

    def test_failed_outcome_rolls_back_completed_status(self):
        a=self.book()
        later=BookingService(self.path,clock=lambda:datetime(2026,12,10,11))
        with patch('app.repositories.booking.BookingRepository.insert_outcome',side_effect=DataIntegrityError('simulated write failure')):
            with self.assertRaises(DataIntegrityError):
                later.complete(a['id'],actor_id=3,outcome='Done')
        with closing(connect_database(self.path)) as db:
            self.assertEqual(db.execute('SELECT status FROM appointments WHERE id=?',(a['id'],)).fetchone()[0],'booked')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM appointment_records WHERE appointment_id=?',(a['id'],)).fetchone()[0],0)

    def test_concurrent_booking_only_one_succeeds(self):
        barrier=Barrier(2)
        def worker(patient_id):
            barrier.wait(timeout=5)
            try:
                return self.book(patient_id=patient_id)['status']
            except BookingConflict:
                return 'conflict'
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(worker,[1,2]))
        self.assertCountEqual(results,['booked','conflict'])
        with closing(connect_database(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM appointments WHERE starts_at='2026-12-10 10:00:00'").fetchone()[0],1)
