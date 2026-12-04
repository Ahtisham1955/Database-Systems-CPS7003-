"""Role dashboards show correct metrics, actions and owned records."""
from contextlib import closing
from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from app.database import initialize_database,connect_database
from app.seed import seed_database
from app.repositories.auth import migrate_security
from app.repositories.maintenance import install_indexes
from app.repositories.screens import ScreenRepository
from app.services.auth import AuthService
from app.web import create_app

SECRET='dashboard-test-only-secret-123456789012345'
PASSWORD='Synthetic-dashboard-passphrase!'
NOW='2026-12-04 10:00:00'


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'dashboards.sqlite3'
        initialize_database(self.path);seed_database(self.path);migrate_security(self.path);install_indexes(self.path)
        auth=AuthService(self.path,secret=SECRET)
        auth.create_user('dash_admin',PASSWORD,'admin');auth.create_user('dash_reception',PASSWORD,'receptionist')
        with closing(connect_database(self.path)) as db,db:
            hashed=db.execute("SELECT password_hash FROM users WHERE username='dash_admin'").fetchone()[0]
            db.execute('UPDATE users SET password_hash=?,is_active=1 WHERE id=3',(hashed,))
            db.execute("UPDATE patients SET registered_at='2026-12-04 08:00:00' WHERE id=1")
            fixtures=[(200,1,10,1,'2026-12-04 09:00:00','2026-12-04 09:20:00','booked'),(201,1,10,1,'2026-12-04 12:00:00','2026-12-04 12:20:00','booked'),(202,2,11,2,'2026-12-04 09:00:00','2026-12-04 09:15:00','booked'),(203,3,10,1,'2026-12-04 14:00:00','2026-12-04 14:20:00','cancelled'),(204,1,10,1,'2026-12-03 10:00:00','2026-12-03 10:20:00','completed')]
            for row in fixtures:
                db.execute('INSERT INTO appointments VALUES (?,?,?,?,?,?,?,2,?,?)',(*row,'2026-12-01 09:00:00',NOW))
            db.execute("INSERT INTO appointment_records VALUES (200,204,'Doctor-owned outcome',NULL,'2026-12-10',3,?,?)",(NOW,NOW))
        self.repo=ScreenRepository(self.path)
        self.client=create_app({'TESTING':True,'SECRET_KEY':SECRET,'DATABASE':self.path}).test_client()

    def page(self,username):
        self.client.get('/login')
        with self.client.session_transaction() as state:
            token=state['csrf']
        self.client.post('/login',data={'csrf_token':token,'username':username,'password':PASSWORD})
        with patch('app.ui.utc_now',return_value=datetime(2026,12,4,10)):
            return self.client.get('/')

    def test_admin_management_counts_and_tools(self):
        data=self.repo.dashboard({'role':'admin'},NOW)
        self.assertEqual(data['metrics'],{'patients':3,'professionals':2,'services':2,'accounts':3})
        page=self.page('dash_admin')
        self.assertEqual(page.status_code,200)
        self.assertIn(b'Admin dashboard',page.data)
        self.assertIn(b'Manage healthcare staff',page.data)
        self.assertIn(b'Manage services',page.data)
        self.assertNotIn(b'Visits awaiting completion',page.data)

    def test_reception_today_counts_and_no_staff_management(self):
        data=self.repo.dashboard({'role':'receptionist'},NOW)
        self.assertEqual(data['metrics'],{'today_booked':3,'upcoming':2,'today_cancelled':1,'registrations':1})
        self.assertEqual({row['id'] for row in data['today_rows']},{200,201,202,203})
        page=self.page('dash_reception')
        self.assertIn(b'Front desk dashboard',page.data)
        self.assertIn(b'Register patient',page.data)
        self.assertIn(b'Book appointment',page.data)
        self.assertNotIn(b'Manage healthcare staff',page.data)
        self.assertNotIn(b'Active staff accounts',page.data)
        self.assertNotIn(b'/records/professionals/new',page.data)

    def test_doctor_owned_counts_pending_and_followups(self):
        data=self.repo.dashboard({'role':'clinician','professional_id':10},NOW)
        self.assertEqual(data['metrics'],{'today_visits':2,'pending':1,'completed':1,'followups':1})
        self.assertEqual([row['id'] for row in data['pending_rows']],[200])
        self.assertEqual(data['followups'][0]['appointment_id'],204)
        self.assertTrue(all(row['professional_id']==10 for row in data['rows']))
        page=self.page('demo_sara')
        self.assertIn(b'Doctor dashboard',page.data)
        self.assertIn(b'Visits awaiting completion',page.data)
        self.assertIn(b'/appointments/200/complete',page.data)
        self.assertNotIn(b'/appointments/201/complete',page.data)
        self.assertIn(b'/appointments/204/outcome',page.data)
        self.assertNotIn(b'Sana Example',page.data)
        self.assertNotIn(b'Omar Example',page.data)
        self.assertNotIn(b'/reports',page.data)
        self.assertNotIn(b'/appointments/new',page.data)
        self.assertNotIn(b'Register patient',page.data)

    def test_empty_doctor_has_no_other_professional_records(self):
        data=self.repo.dashboard({'role':'clinician','professional_id':999},NOW)
        self.assertEqual(sum(data['metrics'].values()),0)
        self.assertEqual(data['rows'],[])
        self.assertEqual(data['pending_rows'],[])
        self.assertEqual(data['followups'],[])

    def test_utc_day_end_excluded_and_unknown_role_rejected(self):
        next_day=self.repo.dashboard({'role':'receptionist'},'2026-12-05 00:00:00')
        self.assertEqual(next_day['metrics']['today_booked'],0)
        self.assertEqual(next_day['today_rows'],[])
        with self.assertRaises(PermissionError):
            self.repo.dashboard({'role':'unknown'},NOW)

    def test_authenticated_login_redirects_to_dashboard(self):
        self.page('dash_admin')
        response=self.client.get('/login')
        self.assertEqual(response.status_code,302)
        self.assertTrue(response.headers['Location'].endswith('/'))
