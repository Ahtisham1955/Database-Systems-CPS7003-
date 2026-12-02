"""HTML form workflows exercise real routes, roles, validation and persistence."""
from contextlib import closing
from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from app.database import initialize_database,connect_database
from app.seed import seed_database
from app.repositories.auth import migrate_security
from app.services.auth import AuthService
from app.web import create_app

PASSWORD='Synthetic-ui-passphrase!'
SECRET='ui-test-only-secret-for-tests-123456789'


class ScreenTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'ui.sqlite3'
        initialize_database(self.path);seed_database(self.path);migrate_security(self.path)
        auth=AuthService(self.path,secret=SECRET)
        auth.create_user('uiadmin',PASSWORD,'admin')
        auth.create_user('uireception',PASSWORD,'receptionist')
        # Replace hash in the disposable clinician fixture only.
        with closing(connect_database(self.path)) as db,db:
            hashed=db.execute("SELECT password_hash FROM users WHERE username='uiadmin'").fetchone()[0]
            db.execute('UPDATE users SET password_hash=?,is_active=1 WHERE id IN (3,4)',(hashed,))
        self.app=create_app({'TESTING':True,'SECRET_KEY':SECRET,'DATABASE':self.path})
        self.client=self.app.test_client();self.login('uiadmin')

    def token(self):
        with self.client.session_transaction() as state:
            return state['csrf']

    def login(self,name):
        self.client.get('/login')
        return self.client.post('/login',data={'csrf_token':self.token(),'username':name,'password':PASSWORD})

    def post(self,url,**data):
        return self.client.post(url,data={'csrf_token':self.token(),**data})

    def test_admin_pages_render_and_local_stylesheet_serves(self):
        for url in ('/','/appointments','/records/patients','/records/professionals','/records/services','/records/patients/new','/records/professionals/10/edit','/records/services/1/edit','/appointments/new','/appointments/101/edit','/appointments/101/cancel'):
            with self.subTest(url=url):
                response=self.client.get(url)
                self.assertEqual(response.status_code,200)
                self.assertIn(b'/static/css/app.css',response.data)
                self.assertNotIn(b'<script',response.data)
        css=self.client.get('/static/css/app.css')
        self.assertEqual(css.status_code,200)
        self.assertIn(b'.btn-primary',css.data)
        css.close()

    def test_patient_create_edit_search_delete(self):
        fields=dict(first_name='New',last_name='Example',date_of_birth='2000-01-02',phone='DEMO',email='new@example.invalid',is_active='1')
        self.assertEqual(self.post('/records/patients/new',**fields).status_code,302)
        with closing(connect_database(self.path)) as db:
            ident=db.execute("SELECT id FROM patients WHERE first_name='New'").fetchone()[0]
        self.assertIn(b'new@example.invalid',self.client.get('/records/patients?q=New').data)
        self.assertEqual(self.post(f'/records/patients/{ident}/edit',**{**fields,'phone':'DEMO-EDIT'}).status_code,302)
        self.assertEqual(self.client.get(f'/records/patients/{ident}/delete').status_code,200)
        self.assertEqual(self.post(f'/records/patients/{ident}/delete').status_code,302)
        with closing(connect_database(self.path)) as db:
            self.assertIsNone(db.execute('SELECT id FROM patients WHERE id=?',(ident,)).fetchone())

    def test_validation_csrf_and_referenced_delete_messages(self):
        fields=dict(first_name='Bad',last_name='Example',date_of_birth='2099-01-01',phone='DEMO',email='invalid',is_active='1')
        self.assertEqual(self.post('/records/patients/new',**fields).status_code,400)
        self.assertEqual(self.client.post('/records/patients/new',data=fields).status_code,400)
        response=self.post('/records/patients/1/delete')
        self.assertEqual(response.status_code,409)
        self.assertIn(b'linked to history',response.data)
        self.assertEqual(self.post('/records/services/new',name='Bad',duration_minutes='0',is_active='1').status_code,400)

    def test_staff_services_and_pairing_transaction(self):
        self.assertEqual(self.post('/records/services/new',name='Test Service',duration_minutes='30',description='Demo',is_active='1').status_code,302)
        with closing(connect_database(self.path)) as db:
            sid=db.execute("SELECT id FROM services WHERE name='Test Service'").fetchone()[0]
        self.assertEqual(self.post('/records/professionals/new',first_name='New',last_name='Staff',role='nurse',specialism='Demo',is_active='1',service_ids=str(sid)).status_code,302)
        with closing(connect_database(self.path)) as db:
            pid=db.execute("SELECT id FROM professionals WHERE first_name='New'").fetchone()[0]
            self.assertEqual(db.execute('SELECT is_active FROM professional_services WHERE professional_id=? AND service_id=?',(pid,sid)).fetchone()[0],1)
        self.post(f'/records/professionals/{pid}/edit',first_name='New',last_name='Staff',role='nurse',is_active='1')
        with closing(connect_database(self.path)) as db:
            self.assertEqual(db.execute('SELECT is_active FROM professional_services WHERE professional_id=? AND service_id=?',(pid,sid)).fetchone()[0],0)

    def test_receptionist_permissions_enforced_on_get_and_post(self):
        self.login('uireception')
        self.assertEqual(self.client.get('/records/patients/new').status_code,200)
        self.assertEqual(self.client.get('/records/professionals').status_code,200)
        self.assertEqual(self.client.get('/records/professionals/new').status_code,403)
        self.assertEqual(self.post('/records/services/new',name='Forbidden',duration_minutes='20').status_code,403)
        self.assertNotIn(b'/records/services/new',self.client.get('/records/services').data)

    def test_clinician_scope_notes_and_hidden_actions(self):
        self.login('demo_sara')
        response=self.client.get('/appointments')
        self.assertIn(b'Ali Example',response.data);self.assertNotIn(b'Sana Example',response.data)
        self.assertNotIn(b'/appointments/new',response.data)
        self.assertEqual(self.client.get('/appointments/102/outcome').status_code,404)
        self.assertEqual(self.client.get('/records/patients/1/edit').status_code,403)
        self.assertNotIn(b'Sana Example',self.client.get('/records/patients').data)
        self.assertEqual(self.client.get('/records/services').status_code,403)
        self.login('demo_omar')
        self.assertIn(b'Demo visit completed',self.client.get('/appointments/102/outcome').data)
        self.login('uiadmin')
        self.assertEqual(self.client.get('/appointments/102/outcome').status_code,403)

    def test_booking_form_overlap_reschedule_and_cancel(self):
        fields=dict(patient_id='1',professional_id='10',service_id='1',starts_at='2099-12-10T10:00')
        self.assertEqual(self.post('/appointments/new',**fields).status_code,302)
        self.assertEqual(self.post('/appointments/new',**fields).status_code,400)
        with closing(connect_database(self.path)) as db:
            ident=db.execute("SELECT id FROM appointments WHERE starts_at='2099-12-10 10:00:00'").fetchone()[0]
        self.assertEqual(self.post(f'/appointments/{ident}/edit',professional_id='10',service_id='1',starts_at='2099-12-10T11:00').status_code,302)
        self.assertEqual(self.post(f'/appointments/{ident}/cancel').status_code,302)
        self.assertEqual(self.client.get(f'/appointments/{ident}/edit').status_code,409)

    def test_clinician_completes_own_appointment(self):
        self.login('demo_sara')
        with patch('app.services.booking.utc_now',return_value=datetime(2100,1,1)):
            # The default clock argument is bound at definition; explicitly patch the class used by HTML routes.
            from app.services.booking import BookingService
            with patch('app.ui.BookingService',side_effect=lambda database:BookingService(database,clock=lambda:datetime(2100,1,1))):
                response=self.post('/appointments/101/complete',outcome='UI outcome',administrative_notes='<script>unsafe</script>',follow_up_date='2100-01-02')
        self.assertEqual(response.status_code,302)
        page=self.client.get('/appointments/101/outcome')
        self.assertIn(b'UI outcome',page.data)
        self.assertIn(b'&lt;script&gt;unsafe&lt;/script&gt;',page.data)
        self.assertNotIn(b'<script>unsafe',page.data)

    def test_filters_empty_states_and_error_pages(self):
        self.assertNotIn(b'Ali Example',self.client.get('/appointments?status=completed').data)
        self.assertIn(b'No appointments to show',self.client.get('/appointments?q=not-a-person').data)
        self.assertIn(b'No matching records',self.client.get('/records/patients?q=not-a-person').data)
        self.assertEqual(self.client.get('/records/patients?page=no').status_code,400)
        self.assertEqual(self.client.get('/records/unknown').status_code,404)
        self.assertEqual(self.client.get('/appointments?status=bad').status_code,400)
