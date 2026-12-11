"""Persistence for authentication; every login decision shares a write transaction."""
from pathlib import Path
from app.database import DEFAULT_DATABASE
from app.repositories.records import database_session


def migrate_security(database=DEFAULT_DATABASE):
    with database_session(database) as db:
        db.execute('BEGIN IMMEDIATE')
        version=db.execute('PRAGMA user_version').fetchone()[0]
        if version==2:
            for table in ('auth_sessions','login_attempts'):
                db.execute(f'SELECT * FROM {table} LIMIT 0')
            return False
        if version!=1:
            raise ValueError('Security migration requires schema version 1 or 2')
        # Validate original tables before changing the database.
        for table in ('users','patients','professionals','services','appointments','appointment_records','professional_services'):
            db.execute(f'SELECT * FROM {table} LIMIT 0')
        sql=Path(__file__).resolve().parents[1].joinpath('security-schema.sql').read_text()
        # Execute individual statements within the current transaction (no implicit executescript commit).
        for statement in sql.split(';'):
            if statement.strip():
                db.execute(statement)
        return True


class AuthRepository:
    def __init__(self,db):
        self.db=db

    def user_by_name(self,username):
        return self.db.execute('SELECT * FROM users WHERE username=? COLLATE NOCASE',(username,)).fetchone()

    def attempt(self,key):
        return self.db.execute('SELECT * FROM login_attempts WHERE attempt_key=?',(key,)).fetchone()

    def fail(self,key,now,window):
        row=self.attempt(key)
        count=row['failures']+1 if row and now-row['window_started']<window else 1
        started=row['window_started'] if row and now-row['window_started']<window else now
        self.db.execute('INSERT INTO login_attempts VALUES (?,?,?) ON CONFLICT(attempt_key) DO UPDATE SET failures=excluded.failures,window_started=excluded.window_started',(key,count,started))

    def clear_account_attempts(self,key):
        self.db.execute('DELETE FROM login_attempts WHERE attempt_key=?',(key,))

    def session(self,digest,now):
        return self.db.execute("""SELECT u.* FROM auth_sessions s JOIN users u ON u.id=s.user_id
          WHERE s.token_hash=? AND s.expires_at>? AND u.is_active=1""",(digest,now)).fetchone()

    def add_session(self,digest,user_id,expires,now):
        self.db.execute('DELETE FROM auth_sessions WHERE expires_at<=?',(now,))
        self.db.execute('INSERT INTO auth_sessions VALUES (?,?,?)',(digest,user_id,expires))

    def revoke(self,digest):
        self.db.execute('DELETE FROM auth_sessions WHERE token_hash=?',(digest,))

    def create_user(self,username,password_hash,role,professional_id):
        return self.db.execute('INSERT INTO users(username,password_hash,role,professional_id,is_active) VALUES (?,?,?,?,1)',(username,password_hash,role,professional_id)).lastrowid

    def create_professional_with_active_services(self,first_name,last_name,role,specialism):
        professional_id=self.db.execute('INSERT INTO professionals(first_name,last_name,role,specialism,is_active) VALUES (?,?,?,?,1)',(first_name,last_name,role,specialism)).lastrowid
        self.db.execute('INSERT OR IGNORE INTO professional_services(professional_id,service_id,is_active) SELECT ?,id,1 FROM services WHERE is_active=1',(professional_id,))
        return professional_id
