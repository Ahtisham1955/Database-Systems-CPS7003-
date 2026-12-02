"""Verify report arithmetic, filters, advanced queries and web access."""
from contextlib import closing
from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from app.database import initialize_database,connect_database
from app.seed import seed_database
from app.repositories.auth import migrate_security
from app.repositories.reports import ReportPermissionError
from app.services.auth import AuthService
from app.services.reports import ReportService
from app.web import create_app

PASSWORD='Synthetic-report-passphrase!'
SECRET='report-test-only-secret-long-enough-12345'


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'reports.sqlite3'
        initialize_database(self.path);seed_database(self.path);migrate_security(self.path)
        self.auth=AuthService(self.path,secret=SECRET)
        self.actor=self.auth.create_user('report_admin',PASSWORD,'admin')
        self.service=ReportService(self.path,clock=lambda:datetime(2026,12,2,9))

    def run_report(self,**filters):
        return self.service.run(self.actor,**filters)['tables']

    def test_seed_overview_arithmetic(self):
        summary=self.run_report()['overview'][0]
        self.assertEqual(summary['appointments'],3)
        self.assertEqual(summary['distinct_patients'],3)
        self.assertEqual((summary['booked'],summary['completed'],summary['cancelled']),(1,1,1))
        self.assertEqual(summary['cancellation_percent'],33.33)
        self.assertEqual(summary['avg_non_cancelled_minutes'],17.5)

    def test_service_durations_use_booked_intervals_and_having(self):
        with closing(connect_database(self.path)) as db,db:
            db.execute('UPDATE services SET duration_minutes=99 WHERE id=1')
            db.execute("INSERT INTO services(id,name,duration_minutes) VALUES (3,'Unused service',15)")
        rows=self.run_report()['services']
        self.assertEqual([row['appointments'] for row in rows],[2,1,0])
        self.assertEqual(rows[0]['non_cancelled_minutes'],20.0)
        self.assertEqual(rows[0]['avg_minutes'],20.0)
        self.assertIsNone(rows[2]['avg_minutes'])
        report=self.run_report(min_count='2')
        self.assertEqual([row['service_id'] for row in report['services']],[1])
        self.assertEqual(report['overview'][0]['appointments'],3)

    def test_dense_rank_preserves_ties_and_zero_workload(self):
        with closing(connect_database(self.path)) as db,db:
            db.execute("INSERT INTO professionals(id,first_name,last_name,role) VALUES (20,'Unused','Staff','nurse')")
        rows=self.run_report()['staff']
        self.assertEqual([row['workload_rank'] for row in rows],[1,1,2])
        by_id={row['professional_id']:row for row in rows}
        self.assertEqual(by_id[10]['appointments'],2)
        self.assertEqual(by_id[10]['non_cancelled'],1)
        self.assertEqual(by_id[20]['appointments'],0)

    def test_date_range_includes_end_date_and_optional_bounds(self):
        report=self.run_report(start_date='2026-12-01',end_date='2026-12-01')
        self.assertEqual(report['overview'][0]['appointments'],1)
        self.assertEqual(report['overview'][0]['avg_non_cancelled_minutes'],15.0)
        self.assertEqual(self.run_report(start_date='2026-12-08')['overview'][0]['appointments'],2)
        self.assertEqual(self.run_report(end_date='2026-12-08')['overview'][0]['appointments'],2)

    def test_monthly_counts_and_patient_activity(self):
        report=self.run_report()
        self.assertEqual(report['cancellations'],[{'month':'2026-12','appointments':3,'cancelled':1,'cancellation_percent':33.33}])
        patients={row['patient_id']:row for row in report['patients']}
        self.assertEqual(patients[1]['next_booked_at'],'2026-12-08 10:00:00')
        self.assertEqual(patients[2]['last_completed_at'],'2026-12-01 11:00:00')
        self.assertIsNone(patients[3]['next_booked_at'])
        later=ReportService(self.path,clock=lambda:datetime(2030,1,1)).run(self.actor)
        self.assertTrue(all(row['next_booked_at'] is None for row in later['tables']['patients']))

    def test_followups_use_due_date_and_any_matching_future_booking(self):
        self.assertEqual(self.run_report()['followups'][0]['appointment_id'],102)
        report=self.run_report(start_date='2026-12-15',end_date='2026-12-15')
        self.assertEqual(report['overview'][0]['appointments'],0)
        self.assertEqual(len(report['followups']),1)
        with closing(connect_database(self.path)) as db,db:
            db.execute("INSERT INTO appointments VALUES (200,2,11,2,'2026-12-16 09:00:00','2026-12-16 09:15:00','booked',2,'2026-12-02 09:00:00','2026-12-02 09:00:00')")
        self.assertEqual(self.run_report(start_date='2026-12-15',end_date='2026-12-15')['followups'],[])
        with closing(connect_database(self.path)) as db,db:
            db.execute("UPDATE appointments SET status='cancelled' WHERE id=200")
        self.assertEqual(len(self.run_report()['followups']),1)

    def test_empty_window_null_averages_and_zero_counts(self):
        report=self.run_report(start_date='2099-01-01',end_date='2099-01-02')
        self.assertEqual(report['overview'][0]['appointments'],0)
        self.assertEqual(report['overview'][0]['booked'],0)
        self.assertIsNone(report['overview'][0]['cancellation_percent'])
        self.assertIsNone(report['overview'][0]['avg_non_cancelled_minutes'])
        self.assertEqual(report['patients'],[])
        self.assertEqual(report['followups'],[])
        self.assertTrue(all(row['appointments']==0 for row in report['services']))

    def test_invalid_filters_and_sql_payload_rejected(self):
        for filters in ({'start_date':'2026-02-30'},{'start_date':'20261201'},{'start_date':"2026-12-01' OR 1=1 --"},{'start_date':'2026-12-10','end_date':'2026-12-01'},{'min_count':True},{'min_count':-1},{'min_count':'1 OR 1=1'},{'end_date':'9999-12-31'}):
            with self.subTest(filters=filters),self.assertRaises(ValueError):
                self.run_report(**filters)
        self.assertEqual(self.run_report()['overview'][0]['appointments'],3)

    def test_active_reception_allowed_clinician_and_inactive_forbidden(self):
        with closing(connect_database(self.path)) as db,db:
            db.execute('UPDATE users SET is_active=1 WHERE id IN (2,3)')
        self.assertEqual(self.service.run(2)['tables']['overview'][0]['appointments'],3)
        for actor in (1,3,9999):
            with self.subTest(actor=actor),self.assertRaises(ReportPermissionError):
                self.service.run(actor)
        with closing(connect_database(self.path)) as db,db:
            db.execute('UPDATE users SET is_active=0 WHERE id=?',(self.actor,))
        with self.assertRaises(ReportPermissionError):
            self.run_report()

    def test_html_reports_roles_validation_and_no_clinical_notes(self):
        app=create_app({'TESTING':True,'DATABASE':self.path,'SECRET_KEY':SECRET})
        client=app.test_client()
        self.assertEqual(client.get('/reports').status_code,302)
        def login(name):
            client.get('/login')
            with client.session_transaction() as state:
                token=state['csrf']
            return client.post('/login',data={'csrf_token':token,'username':name,'password':PASSWORD})
        login('report_admin')
        response=client.get('/reports')
        self.assertEqual(response.status_code,200)
        self.assertIn(b'Service activity',response.data)
        self.assertIn(b'Staff workload',response.data)
        self.assertIn(b'33.33%',response.data)
        self.assertNotIn(b'Synthetic training record only',response.data)
        self.assertNotIn(b'password_hash',response.data)
        self.assertEqual(client.get('/reports?start_date=bad').status_code,400)
        self.assertIn(b'No matching records',client.get('/reports?start_date=2099-01-01').data)
        with closing(connect_database(self.path)) as db,db:
            hashed=db.execute('SELECT password_hash FROM users WHERE id=?',(self.actor,)).fetchone()[0]
            db.execute('UPDATE users SET password_hash=?,is_active=1 WHERE id=3',(hashed,))
        login('demo_sara')
        self.assertEqual(client.get('/reports').status_code,403)
        self.assertNotIn(b'href="/reports"',client.get('/').data)
