"""Password hashing, durable throttling and revocable server-side sessions."""
import hashlib
import hmac
import re
import secrets
import time
from werkzeug.security import generate_password_hash, check_password_hash
from app.database import DEFAULT_DATABASE
from app.repositories.auth import AuthRepository
from app.repositories.records import database_session

SESSION_SECONDS=1800
WINDOW=900
DUMMY_HASH=generate_password_hash(secrets.token_urlsafe(32),method='scrypt')
DEFAULT_ADMIN_USERNAME='clinic_admin'
DEFAULT_ADMIN_PASSWORD='RiversideAdmin2026!'
DEFAULT_RECEPTION_USERNAME='clinic_reception'
DEFAULT_RECEPTION_PASSWORD='RiversideReception2026!'
DEFAULT_DOCTOR_USERNAME='clinic_doctor'
DEFAULT_DOCTOR_PASSWORD='RiversideDoctor2026!'


class AuthenticationError(ValueError):
    pass


class LoginThrottled(AuthenticationError):
    pass


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def username_value(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9_.-]{3,64}',value.strip()):
        raise ValueError('Username must be 3-64 letters, digits, dots, underscores or hyphens')
    return value.strip().lower()


def public_user(row):
    return {key:row[key] for key in ('id','username','role','professional_id')}


class AuthService:
    def __init__(self,database=DEFAULT_DATABASE,*,secret,clock=time.time):
        self.database=database
        self.secret=secret.encode() if isinstance(secret,str) else secret
        self.clock=clock

    def create_user(self,username,password,role,professional_id=None):
        username=username_value(username)
        if not isinstance(password,str) or not 12<=len(password)<=128:
            raise ValueError('Password must contain 12-128 characters')
        if role not in ('admin','receptionist','clinician'):
            raise ValueError('Invalid role')
        if professional_id is not None and (type(professional_id) is not int or professional_id<=0):
            raise ValueError('Professional ID must be positive')
        if role=='clinician' and professional_id is None:
            raise ValueError('Clinician requires a professional ID')
        hashed=generate_password_hash(password,method='scrypt')
        with database_session(self.database) as db:
            return AuthRepository(db).create_user(username,hashed,role,professional_id)

    def _ensure_default_user(self,username,password,role,professional_id=None,create_profile=None):
        """Create a static default account once if it does not already exist."""
        username=username_value(username)
        with database_session(self.database) as db:
            db.execute('BEGIN IMMEDIATE')
            repo=AuthRepository(db)
            existing=repo.user_by_name(username)
            if existing is not None:
                return existing['id'],False
            if professional_id is None and create_profile is not None:
                professional_id=create_profile(repo)
            hashed=generate_password_hash(password,method='scrypt')
            user_id=repo.create_user(username,hashed,role,professional_id)
            return user_id,True

    def ensure_default_admin(self,username=DEFAULT_ADMIN_USERNAME,password=DEFAULT_ADMIN_PASSWORD):
        """Create the static admin account once if it does not already exist."""
        return self._ensure_default_user(username,password,'admin')

    def ensure_default_reception(self,username=DEFAULT_RECEPTION_USERNAME,password=DEFAULT_RECEPTION_PASSWORD):
        """Create the static receptionist account once if it does not already exist."""
        return self._ensure_default_user(username,password,'receptionist')

    def ensure_default_doctor(self,username=DEFAULT_DOCTOR_USERNAME,password=DEFAULT_DOCTOR_PASSWORD,professional_id=None):
        """Create the static doctor account once if it does not already exist."""
        if professional_id is not None and (type(professional_id) is not int or professional_id<=0):
            raise ValueError('Professional ID must be positive')
        return self._ensure_default_user(
            username,
            password,
            'clinician',
            professional_id,
            create_profile=lambda repo: repo.create_professional_with_active_services('Clinic','Doctor','doctor','General Practice'),
        )

    def _key(self,value):
        return hmac.new(self.secret,value.encode(),hashlib.sha256).hexdigest()

    def login(self,username,password,ip,old_token=None):
        # Bound work even for malformed inputs and use one generic credential error.
        if not isinstance(username,str) or not isinstance(password,str) or len(username)>64 or len(password)>128:
            raise AuthenticationError('Invalid username or password')
        username=username.strip().lower()
        account_key=self._key('account:'+username)
        ip_key=self._key('ip:'+ip)
        now=int(self.clock())
        failed=False
        with database_session(self.database) as db:
            db.execute('BEGIN IMMEDIATE')
            repo=AuthRepository(db)
            for key,limit in ((account_key,5),(ip_key,25)):
                attempt=repo.attempt(key)
                if attempt and now-attempt['window_started']<WINDOW and attempt['failures']>=limit:
                    raise LoginThrottled('Too many attempts; try again later')
            user=repo.user_by_name(username)
            stored=user['password_hash'] if user and user['password_hash'].startswith('scrypt:') else DUMMY_HASH
            try:
                valid=check_password_hash(stored,password)
            except (ValueError,TypeError):
                valid=False
            if not user or not user['is_active'] or stored==DUMMY_HASH or not valid:
                repo.fail(account_key,now,WINDOW)
                repo.fail(ip_key,now,WINDOW)
                failed=True
            else:
                repo.clear_account_attempts(account_key)
                if old_token:
                    repo.revoke(digest(old_token))
                token=secrets.token_urlsafe(32)
                repo.add_session(digest(token),user['id'],now+SESSION_SECONDS,now)
                result=(token,public_user(user))
        # Raise AFTER transaction commits so failure counters persist.
        if failed:
            raise AuthenticationError('Invalid username or password')
        return result

    def current_user(self,token):
        if not isinstance(token,str) or len(token)>128:
            return None
        with database_session(self.database) as db:
            row=AuthRepository(db).session(digest(token),int(self.clock()))
            return public_user(row) if row else None

    def logout(self,token):
        if token:
            with database_session(self.database) as db:
                AuthRepository(db).revoke(digest(token))
