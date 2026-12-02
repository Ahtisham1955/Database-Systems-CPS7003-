"""One persisted workflow across admin, receptionist and assigned clinician."""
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
from app.services.auth import AuthService
from app.services.booking import BookingService
from app.services.reports import ReportService
from app.web import create_app


class EndToEndTests(unittest.TestCase):
    def test_three_role_workflow_with_indexes(self):
        with tempfile.TemporaryDirectory() as folder:
            database=Path(folder)/'acceptance.sqlite3'
            initialize_database(database);seed_database(database);migrate_security(database);install_indexes(database)
            secret='acceptance-test-only-secret-123456789012345'
            password='Synthetic-acceptance-passphrase!'
            auth=AuthService(database,secret=secret)
            admin=auth.create_user('accept_admin',password,'admin')
            auth.create_user('accept_reception',password,'receptionist')
            app=create_app({'TESTING':True,'DATABASE':database,'SECRET_KEY':secret})
            client=app.test_client()
            def csrf():
                with client.session_transaction() as state:
                    return state['csrf']
            def login(name):
                client.get('/login')
                self.assertEqual(client.post('/login',data={'csrf_token':csrf(),'username':name,'password':password}).status_code,302)
            def post(url,**values):
                return client.post(url,data={'csrf_token':csrf(),**values})
            login('accept_admin')
            self.assertEqual(post('/records/services/new',name='Acceptance Service',duration_minutes='30',is_active='1').status_code,302)
            with closing(connect_database(database)) as db:
                service=db.execute("SELECT id FROM services WHERE name='Acceptance Service'").fetchone()[0]
            self.assertEqual(post('/records/professionals/new',first_name='Acceptance',last_name='Doctor',role='doctor',service_ids=str(service),is_active='1').status_code,302)
            with closing(connect_database(database)) as db:
                professional=db.execute("SELECT id FROM professionals WHERE first_name='Acceptance'").fetchone()[0]
            auth.create_user('accept_clinician',password,'clinician',professional)
            self.assertEqual(post('/records/patients/new',first_name='Acceptance',last_name='Patient',date_of_birth='2000-01-01',phone='DEMO-ACCEPT',email='accept@example.invalid',is_active='1').status_code,302)
            with closing(connect_database(database)) as db:
                patient=db.execute("SELECT id FROM patients WHERE first_name='Acceptance'").fetchone()[0]
            self.assertEqual(post('/appointments/new',patient_id=str(patient),professional_id=str(professional),service_id=str(service),starts_at='2099-01-01T10:00').status_code,302)
            with closing(connect_database(database)) as db:
                appointment=db.execute('SELECT id FROM appointments WHERE patient_id=?',(patient,)).fetchone()[0]
            login('accept_reception')
            self.assertEqual(client.get('/records/services/new').status_code,403)
            self.assertEqual(post(f'/appointments/{appointment}/edit',professional_id=str(professional),service_id=str(service),starts_at='2099-01-02T11:00').status_code,302)
            login('accept_clinician')
            self.assertIn(b'Acceptance Patient',client.get('/appointments').data)
            self.assertNotIn(b'Ali Example',client.get('/appointments').data)
            self.assertEqual(client.get('/reports').status_code,403)
            with patch('app.ui.BookingService',side_effect=lambda path:BookingService(path,clock=lambda:datetime(2100,1,1))):
                self.assertEqual(post(f'/appointments/{appointment}/complete',outcome='Acceptance completed',follow_up_date='2100-01-02').status_code,302)
            self.assertIn(b'Acceptance completed',client.get(f'/appointments/{appointment}/outcome').data)
            login('accept_admin')
            self.assertEqual(client.get('/reports').status_code,200)
            totals=ReportService(database).run(admin)['tables']['overview'][0]
            self.assertEqual((totals['appointments'],totals['completed']),(4,2))
            self.assertEqual(post('/logout').status_code,302)
            self.assertEqual(client.get('/api/me').status_code,401)
            with closing(connect_database(database)) as db:
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(),[])
