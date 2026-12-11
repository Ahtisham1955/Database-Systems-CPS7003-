"""Minimal authenticated web entry point; full Tailwind screens follow later."""
from datetime import timedelta
from functools import wraps
import hmac
import os
from pathlib import Path
import secrets

from werkzeug.exceptions import SecurityError
from flask import Flask, abort, g, jsonify, redirect, render_template, request, session, url_for
from app.database import DEFAULT_DATABASE, PROJECT_ROOT
from app.repositories.records import DatabaseOperationError
from app.repositories import AppointmentRepository
from app.services.auth import AuthService, AuthenticationError, LoginThrottled
from app.services.booking import BookingService, BookingValidationError, BookingPermissionError
from app.repositories.records import RecordNotFound


def create_app(config=None):
    app=Flask(__name__)
    production=os.environ.get('APP_ENV')=='production'
    app.config.from_mapping(DATABASE=DEFAULT_DATABASE,SECRET_KEY=os.environ.get('SECRET_KEY'),
        SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=production,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),MAX_CONTENT_LENGTH=16384,
        TRUSTED_HOSTS=['localhost','127.0.0.1'],TESTING=False)
    if config:
        app.config.update(config)
    if not app.config['SECRET_KEY']:
        if production:
            raise RuntimeError('Production requires an explicit SECRET_KEY')
        path=PROJECT_ROOT/'instance'/'session-secret'
        path.parent.mkdir(exist_ok=True)
        try:
            with path.open('x',encoding='utf-8') as stream:
                stream.write(secrets.token_hex(32))
        except FileExistsError:
            pass
        app.config['SECRET_KEY']=path.read_text().strip()
    if len(app.config['SECRET_KEY'])<32:
        raise RuntimeError('SECRET_KEY must contain at least 32 characters')
    auth=AuthService(app.config['DATABASE'],secret=app.config['SECRET_KEY'])
    if not app.config['TESTING'] and Path(app.config['DATABASE']).exists():
        auth.ensure_default_admin()
        auth.ensure_default_reception()
        auth.ensure_default_doctor()
    app.extensions['auth_service']=auth

    @app.before_request
    def secure_request():
        token=session.get('csrf')
        if not token:
            session['csrf']=secrets.token_urlsafe(32)
        if request.method in ('POST','PUT','PATCH','DELETE'):
            supplied=request.headers.get('X-CSRF-Token') or request.form.get('csrf_token')
            if not isinstance(supplied,str) or not token or not hmac.compare_digest(supplied.encode(),token.encode()):
                abort(400,description='Invalid CSRF token')
        g.user=auth.current_user(session.get('auth_token')) if session.get('auth_token') else None

    @app.after_request
    def headers(response):
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='same-origin'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'self'"
        if app.config['SESSION_COOKIE_SECURE']:
            response.headers['Strict-Transport-Security']='max-age=31536000'
        return response

    def require_login(*roles):
        def decorate(function):
            @wraps(function)
            def wrapped(*args,**kwargs):
                if not g.user:
                    if request.path.startswith('/api/'):
                        abort(401)
                    return redirect(url_for('login'))
                if roles and g.user['role'] not in roles:
                    abort(403)
                return function(*args,**kwargs)
            return wrapped
        return decorate

    @app.route('/login',methods=['GET','POST'])
    def login():
        if request.method=='GET' and g.user:
            return redirect(url_for('home'))
        error=None
        status=200
        if request.method=='POST':
            try:
                token,_=auth.login(request.form.get('username',''),request.form.get('password',''),request.remote_addr or 'unknown',session.get('auth_token'))
                session.clear()
                session.permanent=True
                session['auth_token']=token
                session['csrf']=secrets.token_urlsafe(32)
                return redirect(url_for('home'))
            except LoginThrottled as exception:
                error=str(exception);status=429
            except AuthenticationError as exception:
                error=str(exception);status=401
        return render_template('login.html',error=error),status

    @app.post('/logout')
    @require_login()
    def logout():
        auth.logout(session.get('auth_token'))
        session.clear()
        return redirect(url_for('login'))

    @app.get('/api/me')
    @require_login()
    def me():
        return jsonify(g.user)

    @app.get('/api/appointments')
    @require_login()
    def appointments():
        return jsonify(AppointmentRepository(app.config['DATABASE']).list_for_user(g.user))

    @app.post('/api/appointments')
    @require_login('admin','receptionist')
    def book():
        data=request.get_json()
        if not isinstance(data,dict) or set(data)!={'patient_id','professional_id','service_id','starts_at'}:
            abort(400)
        return jsonify(BookingService(app.config['DATABASE']).book(actor_id=g.user['id'],**data)),201

    @app.post('/api/appointments/<int:appointment_id>/<action>')
    @require_login()
    def change_booking(appointment_id,action):
        data=request.get_json()
        if not isinstance(data,dict):
            abort(400)
        service=BookingService(app.config['DATABASE'])
        if action=='cancel' and not data:
            result=service.cancel(appointment_id,actor_id=g.user['id'])
        elif action=='reschedule' and 'starts_at' in data and set(data)<= {'starts_at','professional_id','service_id'}:
            result=service.reschedule(appointment_id,actor_id=g.user['id'],**data)
        elif action=='complete' and 'outcome' in data and set(data)<= {'outcome','administrative_notes','follow_up_date'}:
            result=service.complete(appointment_id,actor_id=g.user['id'],**data)
        else:
            abort(400)
        return jsonify(result)

    @app.errorhandler(BookingPermissionError)
    def forbidden(error):
        if not request.path.startswith('/api/'):
            return render_template('error.html',code=403,message='You do not have permission for this action.'),403
        return jsonify(error='Forbidden'),403

    @app.errorhandler(BookingValidationError)
    @app.errorhandler(ValueError)
    def invalid(error):
        if not request.path.startswith('/api/'):
            return render_template('error.html',code=400,message=str(error)),400
        return jsonify(error=str(error)),400

    @app.errorhandler(RecordNotFound)
    def missing(error):
        if not request.path.startswith('/api/'):
            return render_template('error.html',code=404,message='Record not found.'),404
        return jsonify(error='Record not found'),404

    @app.errorhandler(DatabaseOperationError)
    def database_error(error):
        app.logger.warning('Database operation failed')
        if not request.path.startswith('/api/'):
            return render_template('error.html',code=503,message='The database is unavailable or the operation was rejected. Try again.'),503
        return jsonify(error='Database unavailable or operation rejected'),503

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(409)
    def http_error(error):
        if isinstance(error,SecurityError):
            return 'Bad request',400
        messages={400:'Check your form details and try again.',403:'You do not have permission to view this page.',404:'The requested record or page was not found.',409:'This record cannot be changed in its current state.'}
        if request.path.startswith('/api/'):
            return jsonify(error=messages[error.code]),error.code
        return render_template('error.html',code=error.code,message=messages[error.code]),error.code

    from app.ui import register_ui
    register_ui(app,require_login)
    return app
