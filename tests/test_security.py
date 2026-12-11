"""Real Flask requests and SQLite authentication integration tests."""
from contextlib import closing
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from werkzeug.security import check_password_hash

from app.database import initialize_database, connect_database
from app.seed import seed_database
from app.repositories.auth import migrate_security
from app.services.auth import (
    AuthService,
    AuthenticationError,
    LoginThrottled,
    DEFAULT_ADMIN_USERNAME,
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_RECEPTION_USERNAME,
    DEFAULT_RECEPTION_PASSWORD,
    DEFAULT_DOCTOR_USERNAME,
    DEFAULT_DOCTOR_PASSWORD,
)
from app.web import create_app

PASSWORD='Synthetic-passphrase-2026!'
SECRET='test-only-secret-not-for-production-123456789'


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'security.sqlite3'
        initialize_database(self.path)
        seed_database(self.path)
        migrate_security(self.path)
        self.now=100000
        self.auth=AuthService(self.path,secret=SECRET,clock=lambda:self.now)
        self.user_id=self.auth.create_user('staff',PASSWORD,'receptionist')
        self.app=create_app({'TESTING':True,'SECRET_KEY':SECRET,'DATABASE':self.path})
        self.client=self.app.test_client()

    def csrf(self,client=None):
        client=client or self.client
        client.get('/login')
        with client.session_transaction() as state:
            return state['csrf']

    def login(self,username='staff',password=PASSWORD,client=None):
        client=client or self.client
        return client.post('/login',data={'csrf_token':self.csrf(client),'username':username,'password':password})

    def test_password_hash_and_create_validation(self):
        with closing(connect_database(self.path)) as db:
            row=db.execute('SELECT * FROM users WHERE id=?',(self.user_id,)).fetchone()
            self.assertNotEqual(row['password_hash'],PASSWORD)
            self.assertTrue(row['password_hash'].startswith('scrypt:'))
            self.assertTrue(check_password_hash(row['password_hash'],PASSWORD))
        for name,password,role,professional in [('x',PASSWORD,'admin',None),('valid','short','admin',None),('valid',PASSWORD,'invalid',None),('valid',PASSWORD,'clinician',None)]:
            with self.subTest(name=name),self.assertRaises(ValueError):
                self.auth.create_user(name,password,role,professional)

    def test_migration_preserves_seed_and_is_idempotent(self):
        self.assertFalse(migrate_security(self.path))
        self.assertEqual(seed_database(self.path),{'inserted':0,'unchanged':18})
        with closing(connect_database(self.path)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM appointments').fetchone()[0],3)
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_login_session_expiry_and_logout_revocation(self):
        token,user=self.auth.login('STAFF',PASSWORD,'test-ip')
        self.assertEqual(user['id'],self.user_id)
        self.assertNotIn('password_hash',user)
        with closing(connect_database(self.path)) as db:
            self.assertNotEqual(db.execute('SELECT token_hash FROM auth_sessions').fetchone()[0],token)
        self.assertIsNotNone(self.auth.current_user(token))
        self.now+=1800
        self.assertIsNone(self.auth.current_user(token))
        token,_=self.auth.login('staff',PASSWORD,'test-ip')
        self.auth.logout(token)
        self.assertIsNone(self.auth.current_user(token))

    def test_relogin_rotates_and_revokes_old_token(self):
        first,_=self.auth.login('staff',PASSWORD,'test-ip')
        second,_=self.auth.login('staff',PASSWORD,'test-ip',old_token=first)
        self.assertNotEqual(first,second)
        self.assertIsNone(self.auth.current_user(first))
        self.assertIsNotNone(self.auth.current_user(second))

    def test_wrong_unknown_and_inactive_credentials_generic(self):
        messages=[]
        for username,password in [('staff','wrong'),('missing',PASSWORD),('demo_admin',PASSWORD)]:
            with self.assertRaises(AuthenticationError) as error:
                self.auth.login(username,password,'test-ip')
            messages.append(str(error.exception))
        self.assertEqual(len(set(messages)),1)

    def test_persistent_throttling_and_window_expiry(self):
        for _ in range(5):
            with self.assertRaises(AuthenticationError):
                self.auth.login('staff','wrong','test-ip')
        other=AuthService(self.path,secret=SECRET,clock=lambda:self.now)
        with self.assertRaises(LoginThrottled):
            other.login('staff',PASSWORD,'different-ip')
        self.now+=900
        token,_=other.login('staff',PASSWORD,'different-ip')
        self.assertIsNotNone(other.current_user(token))

    def test_deactivation_and_role_changes_take_effect_immediately(self):
        token,_=self.auth.login('staff',PASSWORD,'test-ip')
        with closing(connect_database(self.path)) as db,db:
            db.execute("UPDATE users SET role='admin' WHERE id=?",(self.user_id,))
        self.assertEqual(self.auth.current_user(token)['role'],'admin')
        with closing(connect_database(self.path)) as db,db:
            db.execute('UPDATE users SET is_active=0 WHERE id=?',(self.user_id,))
        self.assertIsNone(self.auth.current_user(token))

    def test_login_csrf_rotation_and_cookie_headers(self):
        self.assertEqual(self.client.post('/login',data={'username':'staff','password':PASSWORD}).status_code,400)
        self.csrf()
        self.assertEqual(self.client.post('/login',data={'csrf_token':'invalid-\u2603'}).status_code,400)
        before=self.csrf()
        response=self.client.post('/login',data={'csrf_token':before,'username':'staff','password':PASSWORD})
        self.assertEqual(response.status_code,302)
        cookie=response.headers['Set-Cookie']
        self.assertIn('HttpOnly',cookie)
        self.assertIn('SameSite=Lax',cookie)
        with self.client.session_transaction() as state:
            self.assertNotEqual(before,state['csrf'])
        self.assertEqual(self.client.get('/api/me').status_code,200)
        self.assertNotIn(b'password_hash',self.client.get('/api/me').data)

    def test_anonymous_forged_cookie_and_logout_replay(self):
        self.assertEqual(self.client.get('/api/appointments').status_code,401)
        self.client.set_cookie('session','forged-cookie')
        self.assertEqual(self.client.get('/api/me').status_code,401)
        self.login()
        old_cookie=self.client.get_cookie('session').value
        with self.client.session_transaction() as state:
            csrf=state['csrf']
        self.assertEqual(self.client.get('/logout').status_code,405)
        self.assertEqual(self.client.post('/logout').status_code,400)
        self.assertEqual(self.client.post('/logout',data={'csrf_token':csrf}).status_code,302)
        self.client.set_cookie('session',old_cookie)
        self.assertEqual(self.client.get('/api/me').status_code,401)

    def test_clinician_ownership_and_role_restriction(self):
        # Demo identities stay inactive; use a separate active professional account.
        with closing(connect_database(self.path)) as db,db:
            db.execute('INSERT INTO professionals(id,first_name,last_name,role) VALUES (20,?,?,?)',('Test','Clinician','doctor'))
        self.auth.create_user('clinician',PASSWORD,'clinician',20)
        self.login('clinician')
        self.assertEqual(self.client.get('/api/appointments').json,[])
        with self.client.session_transaction() as state:
            csrf=state['csrf']
        self.assertEqual(self.client.post('/api/appointments',json={'patient_id':1,'professional_id':10,'service_id':1,'starts_at':'2099-12-10 10:00:00'},headers={'X-CSRF-Token':csrf}).status_code,403)
        self.assertEqual(self.client.post('/api/appointments/101/complete',json={'outcome':'Done'},headers={'X-CSRF-Token':csrf}).status_code,403)

    def test_reception_api_uses_session_actor_and_requires_csrf(self):
        self.login()
        with self.client.session_transaction() as state:
            csrf=state['csrf']
        data={'patient_id':1,'professional_id':10,'service_id':1,'starts_at':'2099-12-10 10:00:00'}
        self.assertEqual(self.client.post('/api/appointments',json=data).status_code,400)
        self.assertEqual(self.client.post('/api/appointments',json={**data,'actor_id':1},headers={'X-CSRF-Token':csrf}).status_code,400)
        response=self.client.post('/api/appointments',json=data,headers={'X-CSRF-Token':csrf})
        self.assertEqual(response.status_code,201)
        self.assertEqual(response.json['created_by_user_id'],self.user_id)
        self.assertNotIn('outcome',self.client.get('/api/appointments').json[0])

    def test_security_headers_and_production_configuration(self):
        response=self.client.get('/login')
        self.assertEqual(response.headers['Cache-Control'],'no-store')
        self.assertEqual(response.headers['X-Frame-Options'],'DENY')
        self.assertIn("frame-ancestors 'none'",response.headers['Content-Security-Policy'])
        self.assertEqual(self.client.get('/login',headers={'Host':'evil.invalid'}).status_code,400)
        with patch.dict(os.environ,{'APP_ENV':'production'},clear=True):
            with self.assertRaises(RuntimeError):
                create_app({'DATABASE':self.path})
            prod=create_app({'SECRET_KEY':SECRET,'DATABASE':self.path,'TESTING':True})
            self.assertTrue(prod.config['SESSION_COOKIE_SECURE'])
            self.assertIn('Strict-Transport-Security',prod.test_client().get('/login').headers)

    def test_static_default_admin_created_once_and_login_works(self):
        admin_id,created=self.auth.ensure_default_admin()
        self.assertTrue(created)
        second_id,second_created=self.auth.ensure_default_admin()
        self.assertFalse(second_created)
        self.assertEqual(second_id,admin_id)
        token,user=self.auth.login(DEFAULT_ADMIN_USERNAME,DEFAULT_ADMIN_PASSWORD,'test-ip')
        self.assertEqual(user['id'],admin_id)
        self.assertEqual(user['role'],'admin')
        self.assertIsNotNone(self.auth.current_user(token))
        non_test_app=create_app({'SECRET_KEY':SECRET,'DATABASE':self.path})
        self.assertIsNotNone(non_test_app)
        with closing(connect_database(self.path)) as db:
            count=db.execute('SELECT COUNT(*) FROM users WHERE username=?',(DEFAULT_ADMIN_USERNAME,)).fetchone()[0]
            self.assertEqual(count,1)

    def test_static_default_reception_created_once_and_login_works(self):
        reception_id,created=self.auth.ensure_default_reception()
        self.assertTrue(created)
        second_id,second_created=self.auth.ensure_default_reception()
        self.assertFalse(second_created)
        self.assertEqual(second_id,reception_id)
        token,user=self.auth.login(DEFAULT_RECEPTION_USERNAME,DEFAULT_RECEPTION_PASSWORD,'test-ip')
        self.assertEqual(user['id'],reception_id)
        self.assertEqual(user['role'],'receptionist')
        self.assertIsNotNone(self.auth.current_user(token))
        non_test_app=create_app({'SECRET_KEY':SECRET,'DATABASE':self.path})
        self.assertIsNotNone(non_test_app)
        with closing(connect_database(self.path)) as db:
            count=db.execute('SELECT COUNT(*) FROM users WHERE username=?',(DEFAULT_RECEPTION_USERNAME,)).fetchone()[0]
            self.assertEqual(count,1)

    def test_static_default_doctor_created_once_and_login_works(self):
        doctor_id,created=self.auth.ensure_default_doctor()
        self.assertTrue(created)
        second_id,second_created=self.auth.ensure_default_doctor()
        self.assertFalse(second_created)
        self.assertEqual(second_id,doctor_id)
        token,user=self.auth.login(DEFAULT_DOCTOR_USERNAME,DEFAULT_DOCTOR_PASSWORD,'test-ip')
        self.assertEqual(user['id'],doctor_id)
        self.assertEqual(user['role'],'clinician')
        self.assertIsNotNone(user['professional_id'])
        self.assertIsNotNone(self.auth.current_user(token))
        non_test_app=create_app({'SECRET_KEY':SECRET,'DATABASE':self.path})
        self.assertIsNotNone(non_test_app)
        with closing(connect_database(self.path)) as db:
            count=db.execute('SELECT COUNT(*) FROM users WHERE username=?',(DEFAULT_DOCTOR_USERNAME,)).fetchone()[0]
            self.assertEqual(count,1)
            prof_count=db.execute("SELECT COUNT(*) FROM professionals WHERE first_name='Clinic' AND last_name='Doctor'").fetchone()[0]
            self.assertEqual(prof_count,1)
